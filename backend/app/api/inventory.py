import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import User
from app.services.security import require_roles

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/inventory",
    tags=["Inventory Management"],
)

INVENTORY_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER",
)


@router.get("/")
def get_inventory(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*INVENTORY_ACCESS_ROLES)),
):
    """Retrieve facility-scoped medicine batch inventory records."""
    try:
        query = """
            SELECT
                ib.batch_id,
                ib.facility_id,
                ib.medicine_id,
                f.name AS facility_name,
                m.name AS medicine_name,
                ib.quantity,
                ib.expiry_date,
                ib.received_date

            FROM inventory_batches ib

            JOIN facilities f
                ON f.id = ib.facility_id

            JOIN medicines m
                ON m.id = ib.medicine_id
        """

        params = {}

        if current_user.role == "FACILITY_PHARMACIST":
            if not current_user.facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility.",
                )

            query += " WHERE ib.facility_id = :facility_id"
            params["facility_id"] = current_user.facility_id

        query += """
            ORDER BY
                ib.expiry_date ASC,
                m.name ASC
        """

        records = db.execute(text(query), params).mappings().all()
        inventory = [dict(row) for row in records]

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_records": len(inventory),
            "data": inventory,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Inventory retrieval failed.")
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve inventory batches.",
        )
