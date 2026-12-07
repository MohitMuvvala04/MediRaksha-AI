from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.models import User
from app.services.security import require_roles
from app.services.unsplash_service import (
    UnsplashServiceError,
    fetch_healthcare_images,
    list_supported_categories,
)

router = APIRouter(
    prefix="/api/media",
    tags=["Media & Imagery"],
)

MEDIA_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER",
)


@router.get("/categories")
def get_media_categories(
    current_user: User = Depends(require_roles(*MEDIA_ACCESS_ROLES)),
):
    """Return supported Unsplash healthcare image categories."""
    return {
        "success": True,
        "requested_by": current_user.role,
        "categories": list_supported_categories(),
    }


@router.get("/healthcare-images")
def get_healthcare_images(
    category: str = Query(
        default="Hospital",
        min_length=1,
        max_length=60,
        description=(
            "Supported categories: Hospital, Healthcare facility, Pharmacy, "
            "Pharmaceutical warehouse, Healthcare professionals"
        ),
    ),
    per_page: int = Query(default=6, ge=1, le=20),
    orientation: str = Query(
        default="landscape",
        pattern="^(landscape|portrait|squarish)$",
    ),
    current_user: User = Depends(require_roles(*MEDIA_ACCESS_ROLES)),
):
    """
    Fetch curated healthcare imagery from Unsplash via backend proxy with caching
    and full photographer attribution metadata.
    """
    try:
        result = fetch_healthcare_images(
            category=category,
            per_page=per_page,
            orientation=orientation,
        )
        result["requested_by"] = current_user.role
        return result

    except UnsplashServiceError as exc:
        headers = (
            {"Retry-After": str(exc.retry_after)}
            if exc.retry_after is not None
            else None
        )
        raise HTTPException(
            status_code=exc.status_code,
            detail={
                "success": False,
                "error_code": exc.error_code,
                "message": exc.message,
            },
            headers=headers,
        )
