from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.models.models import User
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/expiry",
    tags=["Expiry Intelligence"]
)


# ============================================================
# ROLE CONFIGURATION
# ============================================================

EXPIRY_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST"
)


# ============================================================
# HELPER: FACILITY ACCESS CONTROL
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
                detail="You can only access your assigned facility."
            )

        query += " AND e.facility_id = :authorized_facility_id"

        params["authorized_facility_id"] = (
            current_user.facility_id
        )

    elif requested_facility_id:

        query += " AND e.facility_id = :facility_id"

        params["facility_id"] = requested_facility_id

    return query, params


# ============================================================
# GET ALL EXPIRY INTELLIGENCE
# ============================================================

@router.get("/")
def get_expiry_intelligence(

    risk_level: str | None = Query(
        default=None,
        max_length=20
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
        require_roles(*EXPIRY_ACCESS_ROLES)
    )

):

    try:

        # Validate expiry risk filter.

        if risk_level:

            risk_level = risk_level.strip().upper()

            allowed_risks = (
                "HIGH",
                "MEDIUM",
                "LOW"
            )

            if risk_level not in allowed_risks:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid expiry risk level."
                )

        query = """
            SELECT
                e.batch_id,
                e.facility_id,
                f.name AS facility_name,
                e.medicine_id,
                m.name AS medicine_name,
                e.current_quantity,
                e.daily_demand,
                e.expiry_date,
                e.days_to_expiry,
                e.predicted_expiry_waste,
                e.expiry_risk,
                e.recommendation

            FROM expiry_intelligence e

            JOIN facilities f
                ON e.facility_id = f.id

            JOIN medicines m
                ON e.medicine_id = m.id

            WHERE 1=1
        """

        params = {}

        # Apply facility authorization.

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            facility_id
        )

        # Apply optional filters.

        if risk_level:

            query += """
                AND UPPER(e.expiry_risk) = :risk_level
            """

            params["risk_level"] = risk_level

        if medicine_id:

            query += """
                AND e.medicine_id = :medicine_id
            """

            params["medicine_id"] = medicine_id

        query += """
            ORDER BY e.days_to_expiry ASC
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

            "total_batches": len(records),

            "data": records

        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Expiry intelligence error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve expiry intelligence."
        )


# ============================================================
# GET HIGH-RISK EXPIRY BATCHES
# ============================================================

@router.get("/high-risk")
def get_high_risk_expiry(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*EXPIRY_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT
                e.batch_id,
                e.facility_id,
                f.name AS facility_name,
                e.medicine_id,
                m.name AS medicine_name,
                e.current_quantity,
                e.daily_demand,
                e.expiry_date,
                e.days_to_expiry,
                e.predicted_expiry_waste,
                e.expiry_risk,
                e.recommendation

            FROM expiry_intelligence e

            JOIN facilities f
                ON e.facility_id = f.id

            JOIN medicines m
                ON e.medicine_id = m.id

            WHERE UPPER(e.expiry_risk) = 'HIGH'
        """

        params = {}

        query, params = apply_facility_access(
            query,
            params,
            current_user,
            None
        )

        query += """
            ORDER BY e.days_to_expiry ASC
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

            "high_risk_batches": len(records),

            "data": records

        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"High-risk expiry error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve high-risk expiry batches."
        )


# ============================================================
# EXPIRY SUMMARY
# ============================================================

@router.get("/summary")
def get_expiry_summary(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*EXPIRY_ACCESS_ROLES)
    )

):

    try:

        query = """
            SELECT

                COUNT(*) AS total_batches,

                COUNT(*) FILTER (
                    WHERE UPPER(expiry_risk) = 'HIGH'
                ) AS high_risk_batches,

                COUNT(*) FILTER (
                    WHERE UPPER(expiry_risk) = 'MEDIUM'
                ) AS medium_risk_batches,

                COUNT(*) FILTER (
                    WHERE UPPER(expiry_risk) = 'LOW'
                ) AS low_risk_batches,

                COALESCE(
                    SUM(predicted_expiry_waste), 0
                ) AS predicted_expiry_waste

            FROM expiry_intelligence e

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

        print(f"Expiry summary error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve expiry summary."
        )