from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Facility, Medicine, User
from app.services.security import require_roles


router = APIRouter(
    prefix="/api",
    tags=["Master Data"]
)


# ============================================================
# ACCESS ROLES
# ============================================================

MASTER_DATA_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


# ============================================================
# GET FACILITIES
# ============================================================

@router.get("/facilities")
def get_facilities(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*MASTER_DATA_ROLES)
    )
):

    try:

        query = db.query(Facility)

        # Facility pharmacists can only see their assigned facility.

        if current_user.role == "FACILITY_PHARMACIST":

            if not current_user.facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility."
                )

            query = query.filter(
                Facility.id == current_user.facility_id
            )

        facilities = query.order_by(Facility.id).all()

        return {
            "success": True,
            "requested_by": current_user.role,
            "total": len(facilities),

            "facilities": [
                {
                    "id": f.id,
                    "name": f.name,
                    "type": f.type,
                    "area": f.area,
                    "latitude": f.latitude,
                    "longitude": f.longitude,
                    "is_warehouse": f.is_warehouse
                }
                for f in facilities
            ]
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Facility retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve facilities."
        )


# ============================================================
# GET MEDICINES
# ============================================================

@router.get("/medicines")
def get_medicines(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*MASTER_DATA_ROLES)
    )
):

    try:

        medicines = (
            db.query(Medicine)
            .order_by(Medicine.id)
            .all()
        )

        return {
            "success": True,
            "requested_by": current_user.role,
            "total": len(medicines),

            "medicines": [
                {
                    "id": m.id,
                    "name": m.name,
                    "category": m.category,
                    "unit": m.unit,
                    "lead_time_days": m.lead_time_days
                }
                for m in medicines
            ]
        }

    except Exception as error:

        print(f"Medicine retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve medicines."
        )