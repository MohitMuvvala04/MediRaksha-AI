from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.services.security import get_current_user


router = APIRouter(
    prefix="/api/inventory",
    tags=["Inventory Management"]
)


@router.get("/")
def get_inventory(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):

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

    # Restrict facility pharmacists to their own facility.
    if current_user.role == "FACILITY_PHARMACIST":
        query += " WHERE ib.facility_id = :facility_id"
        params["facility_id"] = current_user.facility_id

    query += """
        ORDER BY
            ib.expiry_date ASC,
            m.name ASC
    """

    records = db.execute(
        text(query),
        params
    ).mappings().all()

    inventory = [dict(row) for row in records]

    return {
        "success": True,
        "total_records": len(inventory),
        "data": inventory
    }