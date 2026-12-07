from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import Facility, Medicine

router = APIRouter(
    tags=["Reference Data"]
)


# GET all facilities
@router.get("/api/facilities")
def get_facilities(db: Session = Depends(get_db)):

    try:
        facilities = db.query(Facility).order_by(Facility.name).all()

        return {
            "success": True,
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

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# GET all medicines
@router.get("/api/medicines")
def get_medicines(db: Session = Depends(get_db)):

    try:
        medicines = db.query(Medicine).order_by(Medicine.name).all()

        return {
            "success": True,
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

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )