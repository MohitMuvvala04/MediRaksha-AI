from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.models.models import User
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/procurement",
    tags=["Procurement Intelligence"]
)


# ============================================================
# ROLE CONFIGURATION
# ============================================================

PROCUREMENT_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


# ============================================================
# FACILITY ACCESS CONTROL
# ============================================================

def apply_facility_access(
    query,
    params,
    current_user: User,
    requested_facility_id: str | None
):

    if current_user.role == "FACILITY_PHARMACIST":

        if not current_user.facility_id:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a facility."
            )

        if (
            requested_facility_id
            and requested_facility_id != current_user.facility_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only access procurement records for your assigned facility."
            )

        query += """
            AND p.facility_id = :authorized_facility_id
        """

        params["authorized_facility_id"] = (
            current_user.facility_id
        )

    elif requested_facility_id:

        query += """
            AND p.facility_id = :facility_id
        """

        params["facility_id"] = requested_facility_id

    return query, params


# ============================================================
# GET ALL PROCUREMENT RECOMMENDATIONS
# ============================================================

@router.get("/")
def get_procurement_recommendations(

    status: str | None = Query(
        default=None,
        max_length=30
    ),

    facility_id: str | None = Query(
        default=None,
        max_length=100
    ),

    medicine_id: str | None = Query(
        default=None,
        max_length=100
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*PROCUREMENT_ACCESS_ROLES)
    )

):

    try:

        if status:

            status = status.strip().upper()

            allowed_statuses = (
                "REORDER_NOW",
                "MONITOR",
                "STOCK_SUFFICIENT",
                "NO_DEMAND"
            )

            if status not in allowed_statuses:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid procurement status."
                )

        query = """
            SELECT
                p.id,
                p.facility_id,
                p.facility_name,
                p.medicine_id,
                p.medicine_name,
                p.current_stock,
                p.average_daily_demand,
                p.lead_time_days,
                p.safety_stock_days,
                p.review_period_days,
                p.reorder_point,
                p.target_stock,
                p.approved_incoming_transfers,
                p.approved_outgoing_transfers,
                p.inventory_position,
                p.recommended_order_quantity,
                p.procurement_status

            FROM procurement_recommendations p

            WHERE 1=1
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            facility_id
        )

        if status:

            query += """
                AND UPPER(p.procurement_status) = :status
            """

            params["status"] = status

        if medicine_id:

            query += """
                AND p.medicine_id = :medicine_id
            """

            params["medicine_id"] = medicine_id

        query += """
            ORDER BY p.recommended_order_quantity DESC
        """

        result = db.execute(
            text(query),
            params
        ).mappings().all()

        records = [
            dict(row)
            for row in result
        ]

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_records": len(records),
            "data": records
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Procurement retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve procurement recommendations."
        )


# ============================================================
# GET IMMEDIATE REORDER REQUIREMENTS
# ============================================================

@router.get("/urgent")
def get_urgent_procurement(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*PROCUREMENT_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT p.*

            FROM procurement_recommendations p

            WHERE UPPER(p.procurement_status) = 'REORDER_NOW'
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            None
        )

        query += """
            ORDER BY p.recommended_order_quantity DESC
        """

        result = db.execute(
            text(query),
            params
        ).mappings().all()

        records = [
            dict(row)
            for row in result
        ]

        return {
            "success": True,
            "requested_by": current_user.role,
            "urgent_reorders": len(records),
            "data": records
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Urgent procurement error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve urgent procurement."
        )


# ============================================================
# PROCUREMENT SUMMARY
# ============================================================

@router.get("/summary")
def get_procurement_summary(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*PROCUREMENT_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT

                COUNT(*) AS total_records,

                COUNT(*) FILTER (
                    WHERE UPPER(p.procurement_status) = 'REORDER_NOW'
                ) AS reorder_now,

                COUNT(*) FILTER (
                    WHERE UPPER(p.procurement_status) = 'MONITOR'
                ) AS monitor,

                COUNT(*) FILTER (
                    WHERE UPPER(p.procurement_status) = 'STOCK_SUFFICIENT'
                ) AS stock_sufficient,

                COUNT(*) FILTER (
                    WHERE UPPER(p.procurement_status) = 'NO_DEMAND'
                ) AS no_demand,

                COALESCE(
                    SUM(p.recommended_order_quantity), 0
                ) AS total_recommended_units

            FROM procurement_recommendations p

            WHERE 1=1
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            None
        )

        result = db.execute(
            text(query),
            params
        ).mappings().first()

        return {
            "success": True,
            "requested_by": current_user.role,
            "summary": dict(result)
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Procurement summary error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve procurement summary."
        )


# ============================================================
# GET PROCUREMENT BY FACILITY
# ============================================================

@router.get("/facility/{facility_id}")
def get_facility_procurement(

    facility_id: str,

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*PROCUREMENT_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT p.*

            FROM procurement_recommendations p

            WHERE 1=1
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            facility_id
        )

        query += """
            ORDER BY p.recommended_order_quantity DESC
        """

        result = db.execute(
            text(query),
            params
        ).mappings().all()

        if not result:

            raise HTTPException(
                status_code=404,
                detail="No procurement records found for this facility."
            )

        return {
            "success": True,
            "requested_by": current_user.role,
            "facility_id": facility_id,
            "total_records": len(result),
            "data": [
                dict(row)
                for row in result
            ]
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Facility procurement error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve facility procurement."
        )