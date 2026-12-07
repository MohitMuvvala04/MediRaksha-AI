from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.models.models import User
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/transfers",
    tags=["Smart Redistribution"]
)


# ============================================================
# ROLE CONFIGURATION
# ============================================================

TRANSFER_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST"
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
                detail="You can only access transfers involving your assigned facility."
            )

        query += """
            AND (
                t.donor_facility_id = :authorized_facility_id
                OR t.recipient_facility_id = :authorized_facility_id
            )
        """

        params["authorized_facility_id"] = (
            current_user.facility_id
        )

    elif requested_facility_id:

        query += """
            AND (
                t.donor_facility_id = :facility_id
                OR t.recipient_facility_id = :facility_id
            )
        """

        params["facility_id"] = requested_facility_id

    return query, params


# ============================================================
# GET ALL TRANSFER PROPOSALS
# ============================================================

@router.get("/")
def get_transfer_proposals(

    status: str | None = Query(
        default=None,
        max_length=30
    ),

    facility_id: str | None = Query(
        default=None,
        max_length=100
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*TRANSFER_ACCESS_ROLES)
    )

):

    try:

        if status:

            status = status.strip().upper()

            allowed_statuses = (
                "PENDING_APPROVAL",
                "APPROVED",
                "REJECTED"
            )

            if status not in allowed_statuses:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid transfer status."
                )

        query = """
            SELECT
                t.proposal_id,
                t.donor_facility_id,
                df.name AS donor_facility_name,
                t.recipient_facility_id,
                rf.name AS recipient_facility_name,
                t.medicine_id,
                m.name AS medicine_name,
                t.batch_id,
                t.proposed_quantity,
                t.donor_stock_before_transfer,
                t.donor_remaining_stock,
                t.recipient_stock_before_transfer,
                t.recipient_stock_after_transfer,
                t.recipient_days_of_stock,
                t.recipient_days_after_transfer,
                t.distance_km,
                t.travel_time_hours,
                t.arrival_date,
                t.expiry_date,
                t.days_to_expiry,
                t.expiry_feasibility,
                t.reason,
                t.generated_date,
                t.status

            FROM transfer_proposals t

            JOIN facilities df
                ON t.donor_facility_id = df.id

            JOIN facilities rf
                ON t.recipient_facility_id = rf.id

            JOIN medicines m
                ON t.medicine_id = m.id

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
                AND UPPER(t.status) = :status
            """

            params["status"] = status

        query += """
            ORDER BY t.generated_date DESC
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
            "total_proposals": len(records),
            "data": records
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Transfer retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve transfer proposals."
        )


# ============================================================
# GET PENDING TRANSFER PROPOSALS
# ============================================================

@router.get("/pending")
def get_pending_transfers(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*TRANSFER_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT
                t.proposal_id,
                t.donor_facility_id,
                df.name AS donor_facility_name,
                t.recipient_facility_id,
                rf.name AS recipient_facility_name,
                t.medicine_id,
                m.name AS medicine_name,
                t.batch_id,
                t.proposed_quantity,
                t.donor_remaining_stock,
                t.recipient_days_after_transfer,
                t.distance_km,
                t.travel_time_hours,
                t.expiry_date,
                t.days_to_expiry,
                t.reason,
                t.status

            FROM transfer_proposals t

            JOIN facilities df
                ON t.donor_facility_id = df.id

            JOIN facilities rf
                ON t.recipient_facility_id = rf.id

            JOIN medicines m
                ON t.medicine_id = m.id

            WHERE UPPER(t.status) = 'PENDING_APPROVAL'
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            None
        )

        query += """
            ORDER BY t.distance_km ASC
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
            "pending_proposals": len(records),
            "data": records
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Pending transfer retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve pending transfers."
        )


# ============================================================
# TRANSFER SUMMARY
# ============================================================

@router.get("/summary")
def get_transfer_summary(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*TRANSFER_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT

                COUNT(*) AS total_proposals,

                COUNT(*) FILTER (
                    WHERE UPPER(t.status) = 'PENDING_APPROVAL'
                ) AS pending_proposals,

                COUNT(*) FILTER (
                    WHERE UPPER(t.status) = 'APPROVED'
                ) AS approved_proposals,

                COUNT(*) FILTER (
                    WHERE UPPER(t.status) = 'REJECTED'
                ) AS rejected_proposals,

                COALESCE(
                    SUM(t.proposed_quantity) FILTER (
                        WHERE UPPER(t.status) = 'PENDING_APPROVAL'
                    ), 0
                ) AS pending_transfer_units,

                COALESCE(
                    SUM(t.proposed_quantity) FILTER (
                        WHERE UPPER(t.status) = 'APPROVED'
                    ), 0
                ) AS approved_transfer_units

            FROM transfer_proposals t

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

        print(f"Transfer summary error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve transfer summary."
        )