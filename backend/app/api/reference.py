from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Facility, Medicine, User
from app.services.security import require_roles

router = APIRouter(
    tags=["Reference Data"]
)

MASTER_DATA_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER",
)


# GET all facilities (authenticated and facility-scoped)
@router.get("/api/facilities")
def get_facilities(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MASTER_DATA_ROLES)),
):

    try:
        query = db.query(Facility)
        if current_user.role == "FACILITY_PHARMACIST":
            if not current_user.facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility.",
                )
            query = query.filter(Facility.id == current_user.facility_id)

        facilities = query.order_by(Facility.name).all()

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_facilities": len(facilities),
            "facilities": [
                {
                    "id": item.id,
                    "name": item.name,
                    "type": item.type,
                    "area": item.area,
                    "latitude": item.latitude,
                    "longitude": item.longitude,
                    "is_warehouse": item.is_warehouse
                }
                for item in facilities
            ]
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve facilities."
        )


# GET all medicines (authenticated)
@router.get("/api/medicines")
def get_medicines(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MASTER_DATA_ROLES)),
):

    try:
        medicines = db.query(Medicine).order_by(Medicine.name).all()

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_medicines": len(medicines),
            "medicines": [
                {
                    "id": item.id,
                    "name": item.name,
                    "category": item.category,
                    "unit": item.unit,
                    "lead_time_days": item.lead_time_days
                }
                for item in medicines
            ]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve medicines."
        )