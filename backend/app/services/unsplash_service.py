import copy
import logging
import os
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load backend/.env without overriding process environment variables
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=False)

UNSPLASH_SEARCH_URL = "https://api.unsplash.com/search/photos"
UNSPLASH_BASE_URL = "https://unsplash.com"
UNSPLASH_UTM_SOURCE = "mediraksha_ai"
UNSPLASH_TIMEOUT_SECONDS = 8
UNSPLASH_DEFAULT_CACHE_TTL_SECONDS = 3600
UNSPLASH_CACHE_MAX_ENTRIES = 64

ALLOWED_ORIENTATIONS = ("landscape", "portrait", "squarish")

HEALTHCARE_IMAGE_CATEGORIES: dict[str, dict[str, str]] = {
    "hospital": {
        "key": "hospital",
        "label": "Hospital",
        "query": "modern hospital building medical center",
    },
    "healthcare_facility": {
        "key": "healthcare_facility",
        "label": "Healthcare facility",
        "query": "medical clinic healthcare facility interior",
    },
    "pharmacy": {
        "key": "pharmacy",
        "label": "Pharmacy",
        "query": "pharmacy medicine shelves pharmacist",
    },
    "pharmaceutical_warehouse": {
        "key": "pharmaceutical_warehouse",
        "label": "Pharmaceutical warehouse",
        "query": "pharmaceutical warehouse medical logistics storage",
    },
    "healthcare_professionals": {
        "key": "healthcare_professionals",
        "label": "Healthcare professionals",
        "query": "healthcare professionals doctors pharmacists hospital team",
    },
}


class UnsplashServiceError(Exception):
    """Base exception for Unsplash integration errors."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 502,
        error_code: str = "UNSPLASH_ERROR",
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.retry_after = retry_after


class UnsplashConfigurationError(UnsplashServiceError):
    """Raised when UNSPLASH_ACCESS_KEY is missing or empty."""

    def __init__(self) -> None:
        super().__init__(
            "Unsplash imagery service is not configured on the server.",
            status_code=503,
            error_code="UNSPLASH_NOT_CONFIGURED",
        )


class UnsplashValidationError(UnsplashServiceError):
    """Raised when query parameters fail validation."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=400,
            error_code="UNSPLASH_INVALID_REQUEST",
        )


class UnsplashRateLimitError(UnsplashServiceError):
    """Raised when Unsplash API rate limits are exceeded."""

    def __init__(self, retry_after: int | None = None) -> None:
        super().__init__(
            "Unsplash API rate limit reached. Please try again later.",
            status_code=429,
            error_code="UNSPLASH_RATE_LIMITED",
            retry_after=retry_after,
        )


class UnsplashUpstreamError(UnsplashServiceError):
    """Raised when Unsplash API returns an unexpected error or times out."""

    def __init__(
        self,
        message: str = "Unable to retrieve healthcare images from Unsplash right now.",
        *,
        status_code: int = 502,
        error_code: str = "UNSPLASH_UPSTREAM_ERROR",
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            error_code=error_code,
        )


_cache_lock = threading.Lock()
_image_cache: OrderedDict[tuple[str, int, str], tuple[float, dict[str, Any]]] = (
    OrderedDict()
)


def clear_unsplash_cache() -> None:
    """Clear all cached Unsplash responses."""
    with _cache_lock:
        _image_cache.clear()


def _get_cache_ttl_seconds() -> int:
    raw = os.getenv("UNSPLASH_CACHE_TTL_SECONDS", "").strip()
    if raw:
        try:
            parsed = int(raw)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return UNSPLASH_DEFAULT_CACHE_TTL_SECONDS


def _get_unsplash_access_key() -> str:
    """Read UNSPLASH_ACCESS_KEY securely from environment variables."""
    return os.getenv("UNSPLASH_ACCESS_KEY", "").strip()


def list_supported_categories() -> list[dict[str, str]]:
    """Return all supported healthcare imagery categories."""
    return [
        {
            "key": meta["key"],
            "label": meta["label"],
        }
        for meta in HEALTHCARE_IMAGE_CATEGORIES.values()
    ]


def resolve_category(raw_category: str) -> dict[str, str]:
    """Normalize user-supplied category names or slugs into canonical category metadata."""
    normalized = re.sub(r"[\s\-]+", "_", (raw_category or "").strip().lower())
    normalized = re.sub(r"_+", "_", normalized).strip("_")

    meta = HEALTHCARE_IMAGE_CATEGORIES.get(normalized)
    if not meta:
        supported = ", ".join(item["label"] for item in HEALTHCARE_IMAGE_CATEGORIES.values())
        raise UnsplashValidationError(
            f"Unsupported image category. Supported categories: {supported}."
        )
    return meta


def _with_attribution_utm(raw_url: str | None) -> str | None:
    """Append Unsplash referral UTM parameters to attribution links safely."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    params["utm_source"] = UNSPLASH_UTM_SOURCE
    params["utm_medium"] = "referral"
    return urlunparse(parsed._replace(query=urlencode(params)))


def _parse_retry_after(headers: Any) -> int | None:
    if not headers:
        return None
    raw = headers.get("Retry-After")
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except (TypeError, ValueError):
            return None
    return None


def _normalize_photo(photo: dict[str, Any], category_label: str) -> dict[str, Any]:
    """Extract only safe public image URLs, photographer metadata, and attribution links."""
    urls = photo.get("urls") or {}
    user = photo.get("user") or {}
    user_links = user.get("links") or {}
    photo_links = photo.get("links") or {}

    photographer_name = (user.get("name") or "").strip() or "Unsplash Contributor"
    photographer_username = (user.get("username") or "").strip() or None
    profile_url = _with_attribution_utm(user_links.get("html"))
    photo_url = _with_attribution_utm(photo_links.get("html"))
    unsplash_url = _with_attribution_utm(UNSPLASH_BASE_URL)

    return {
        "id": photo.get("id"),
        "description": (
            photo.get("alt_description")
            or photo.get("description")
            or category_label
        ),
        "width": photo.get("width"),
        "height": photo.get("height"),
        "color": photo.get("color"),
        "urls": {
            "thumb": urls.get("thumb"),
            "small": urls.get("small"),
            "regular": urls.get("regular"),
            "full": urls.get("full"),
        },
        "photographer": {
            "name": photographer_name,
            "username": photographer_username,
            "profile_url": profile_url,
        },
        "attribution": {
            "source": "Unsplash",
            "photo_url": photo_url,
            "unsplash_url": unsplash_url,
            "credit_text": f"Photo by {photographer_name} on Unsplash",
        },
    }


def _get_cached_entry(
    cache_key: tuple[str, int, str],
    now: float,
    ttl_seconds: int,
) -> dict[str, Any] | None:
    with _cache_lock:
        entry = _image_cache.get(cache_key)
        if not entry:
            return None
        cached_at, payload = entry
        elapsed = now - cached_at
        if elapsed >= ttl_seconds:
            _image_cache.pop(cache_key, None)
            return None

        _image_cache.move_to_end(cache_key)
        result = copy.deepcopy(payload)
        result["cached"] = True
        result["cache_ttl_seconds"] = ttl_seconds
        result["cache_expires_in_seconds"] = max(1, int(ttl_seconds - elapsed))
        return result


def _store_cache_entry(
    cache_key: tuple[str, int, str],
    now: float,
    payload: dict[str, Any],
) -> None:
    with _cache_lock:
        _image_cache[cache_key] = (now, copy.deepcopy(payload))
        _image_cache.move_to_end(cache_key)
        while len(_image_cache) > UNSPLASH_CACHE_MAX_ENTRIES:
            _image_cache.popitem(last=False)


def fetch_healthcare_images(
    category: str,
    *,
    per_page: int = 6,
    orientation: str = "landscape",
) -> dict[str, Any]:
    """
    Retrieve cached or live Unsplash images for an approved healthcare category.
    Never exposes or logs UNSPLASH_ACCESS_KEY.
    """
    category_meta = resolve_category(category)

    if per_page < 1 or per_page > 20:
        raise UnsplashValidationError("per_page must be between 1 and 20.")

    normalized_orientation = (orientation or "landscape").strip().lower()
    if normalized_orientation not in ALLOWED_ORIENTATIONS:
        raise UnsplashValidationError(
            f"orientation must be one of: {', '.join(ALLOWED_ORIENTATIONS)}."
        )

    ttl_seconds = _get_cache_ttl_seconds()
    cache_key = (category_meta["key"], per_page, normalized_orientation)
    now = time.monotonic()

    cached_result = _get_cached_entry(cache_key, now, ttl_seconds)
    if cached_result is not None:
        return cached_result

    access_key = _get_unsplash_access_key()
    if not access_key:
        logger.warning("Unsplash request skipped because UNSPLASH_ACCESS_KEY is not configured.")
        raise UnsplashConfigurationError()

    headers = {
        "Authorization": f"Client-ID {access_key}",
        "Accept-Version": "v1",
    }
    params = {
        "query": category_meta["query"],
        "per_page": per_page,
        "orientation": normalized_orientation,
        "content_filter": "high",
    }

    try:
        response = requests.get(
            UNSPLASH_SEARCH_URL,
            headers=headers,
            params=params,
            timeout=UNSPLASH_TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        logger.warning(
            "Unsplash API request timed out for category=%s.",
            category_meta["key"],
        )
        raise UnsplashUpstreamError(
            "Unsplash imagery request timed out. Please try again shortly.",
            status_code=504,
            error_code="UNSPLASH_TIMEOUT",
        )
    except requests.RequestException:
        logger.warning(
            "Unsplash API network request failed for category=%s.",
            category_meta["key"],
        )
        raise UnsplashUpstreamError()

    remaining = response.headers.get("X-Ratelimit-Remaining")
    if response.status_code == 429 or (
        response.status_code == 403 and str(remaining).strip() == "0"
    ):
        retry_after = _parse_retry_after(response.headers)
        logger.warning(
            "Unsplash API rate limit reached for category=%s (status=%s).",
            category_meta["key"],
            response.status_code,
        )
        raise UnsplashRateLimitError(retry_after=retry_after)

    if response.status_code == 401:
        logger.error("Unsplash API rejected server credentials (status=401).")
        raise UnsplashUpstreamError(
            "Unsplash imagery service credentials were rejected by upstream.",
            status_code=502,
            error_code="UNSPLASH_AUTH_ERROR",
        )

    if response.status_code >= 400:
        logger.warning(
            "Unsplash API returned HTTP %s for category=%s.",
            response.status_code,
            category_meta["key"],
        )
        raise UnsplashUpstreamError()

    try:
        data = response.json()
    except ValueError:
        logger.warning("Unsplash API returned invalid JSON for category=%s.", category_meta["key"])
        raise UnsplashUpstreamError()

    raw_results = data.get("results")
    if not isinstance(raw_results, list):
        logger.warning("Unsplash API response missing results list for category=%s.", category_meta["key"])
        raise UnsplashUpstreamError()

    images = [
        _normalize_photo(photo, category_meta["label"])
        for photo in raw_results
        if isinstance(photo, dict) and (photo.get("urls") or {}).get("regular")
    ]

    payload: dict[str, Any] = {
        "success": True,
        "category": category_meta["key"],
        "category_label": category_meta["label"],
        "orientation": normalized_orientation,
        "count": len(images),
        "total_available": data.get("total", len(images)),
        "cached": False,
        "cache_ttl_seconds": ttl_seconds,
        "source": "Unsplash",
        "images": images,
    }

    _store_cache_entry(cache_key, time.monotonic(), payload)
    return copy.deepcopy(payload)
