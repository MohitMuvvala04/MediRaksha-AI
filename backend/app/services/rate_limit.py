import ipaddress
import os
import threading
import time
from collections import OrderedDict, deque

from fastapi import HTTPException, Request, status

DEFAULT_MAX_BUCKET_KEYS = 4096


def _is_truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def _get_trusted_proxy_count() -> int:
    raw = os.getenv("TRUSTED_PROXY_COUNT", "").strip()
    if raw:
        try:
            return max(0, int(raw))
        except ValueError:
            pass

    if _is_truthy(os.getenv("RENDER")) or _is_truthy(os.getenv("TRUST_PROXY_HEADERS")):
        return 1

    return 0


def _parse_ip(raw_ip: str | None) -> str | None:
    if not raw_ip:
        return None
    candidate = raw_ip.strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def extract_client_ip(http_request: Request | None) -> str:
    """
    Resolve client IP safely without blindly trusting client-supplied X-Forwarded-For.

    When TRUSTED_PROXY_COUNT == 0 (default locally), proxy headers are ignored and
    the peer socket address is used directly. When behind N trusted reverse proxies
    (e.g., TRUSTED_PROXY_COUNT=1 on Render), the Nth IP from the right in
    X-Forwarded-For is selected so client-injected leftmost entries cannot spoof identity.
    """
    if http_request is None:
        return "unknown"

    direct_host = http_request.client.host if http_request.client else None
    direct_ip = _parse_ip(direct_host) or (direct_host.strip() if direct_host else "unknown")

    trusted_proxies = _get_trusted_proxy_count()
    if trusted_proxies <= 0:
        return direct_ip or "unknown"

    forwarded_for = http_request.headers.get("X-Forwarded-For", "").strip()
    if forwarded_for:
        valid_hops = [
            parsed
            for part in forwarded_for.split(",")
            if (parsed := _parse_ip(part)) is not None
        ]
        if len(valid_hops) >= trusted_proxies:
            return valid_hops[-trusted_proxies]

    return direct_ip or "unknown"


class SlidingWindowRateLimiter:
    """Thread-safe, bounded-memory sliding-window rate limiter."""

    def __init__(self, *, max_keys: int = DEFAULT_MAX_BUCKET_KEYS) -> None:
        self._lock = threading.Lock()
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._max_keys = max(16, max_keys)

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()

    def clear_key(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def _prune_key(self, key: str, now: float, window_seconds: int) -> deque[float] | None:
        bucket = self._buckets.get(key)
        if bucket is None:
            return None
        while bucket and (now - bucket[0]) >= window_seconds:
            bucket.popleft()
        if not bucket:
            self._buckets.pop(key, None)
            return None
        return bucket

    def _evict_if_needed(self, now: float, window_seconds: int) -> None:
        if len(self._buckets) < self._max_keys:
            return

        expired_keys = [
            key
            for key, bucket in self._buckets.items()
            if not bucket or (now - bucket[-1]) >= window_seconds
        ]
        for key in expired_keys:
            self._buckets.pop(key, None)

        while len(self._buckets) >= self._max_keys:
            self._buckets.popitem(last=False)

    def check_limits(
        self,
        limits: tuple[tuple[str, int], ...],
        window_seconds: int,
        detail: str,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            for key, limit in limits:
                bucket = self._prune_key(key, now, window_seconds)
                if bucket is not None and len(bucket) >= limit:
                    retry_after = max(1, int(window_seconds - (now - bucket[0])))
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=detail,
                        headers={"Retry-After": str(retry_after)},
                    )

    def record(self, keys: tuple[str, ...], window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            for key in keys:
                bucket = self._prune_key(key, now, window_seconds)
                if bucket is None:
                    self._evict_if_needed(now, window_seconds)
                    bucket = deque()
                    self._buckets[key] = bucket
                else:
                    self._buckets.move_to_end(key)
                bucket.append(now)

    def enforce(
        self,
        limits: tuple[tuple[str, int], ...],
        window_seconds: int,
        detail: str,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            for key, limit in limits:
                bucket = self._prune_key(key, now, window_seconds)
                if bucket is not None and len(bucket) >= limit:
                    retry_after = max(1, int(window_seconds - (now - bucket[0])))
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=detail,
                        headers={"Retry-After": str(retry_after)},
                    )

            for key, _ in limits:
                bucket = self._buckets.get(key)
                if bucket is None:
                    self._evict_if_needed(now, window_seconds)
                    bucket = deque()
                    self._buckets[key] = bucket
                else:
                    self._buckets.move_to_end(key)
                bucket.append(now)


def get_int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default
