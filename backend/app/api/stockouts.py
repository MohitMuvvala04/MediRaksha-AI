from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import (
    StockoutPrediction,
    Facility,
    Medicine,
    User
)
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/stockouts",
    tags=["Stockout Intelligence"]
)


# ============================================================
# ROLE CONFIGURATION
# ============================================================

STOCKOUT_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST"
)


# ============================================================
# HELPER: APPLY FACILITY ACCESS RESTRICTIONS
# ============================================================

def apply_facility_access(
    query,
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

        query = query.filter(
            StockoutPrediction.facility_id == current_user.facility_id
        )

    elif requested_facility_id:

        query = query.filter(
            StockoutPrediction.facility_id == requested_facility_id
        )

    return query


# ============================================================
# GET STOCKOUT INTELLIGENCE
# ============================================================

@router.get("/")
def get_stockouts(
    risk_level: str | None = Query(default=None, max_length=20),
    facility_id: str | None = Query(default=None, max_length=100),
    medicine_id: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*STOCKOUT_ACCESS_ROLES)
    )
):

    try:

        # Validate risk level.

        if risk_level:

            risk_level = risk_level.strip().upper()

            allowed_risks = (
                "CRITICAL",
                "WARNING",
                "SAFE",
                "NO_DEMAND"
            )

            if risk_level not in allowed_risks:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid risk level."
                )

        # Build database query.

        query = (
            db.query(
                StockoutPrediction,
                Facility.name.label("facility_name"),
                Medicine.name.label("medicine_name")
            )
            .join(
                Facility,
                StockoutPrediction.facility_id == Facility.id
            )
            .join(
                Medicine,
                StockoutPrediction.medicine_id == Medicine.id
            )
        )

        # Apply facility-level authorization.

        query = apply_facility_access(
            query,
            current_user,
            facility_id
        )

        # Apply optional filters.

        if risk_level:

            query = query.filter(
                StockoutPrediction.risk_level == risk_level
            )

        if medicine_id:

            query = query.filter(
                StockoutPrediction.medicine_id == medicine_id
            )

        results = query.all()

        # Calculate risk summary.

        critical = 0
        warning = 0
        safe = 0
        no_demand = 0

        stockouts = []

        for prediction, facility_name, medicine_name in results:

            risk = (prediction.risk_level or "").upper()

            if risk == "CRITICAL":
                critical += 1

            elif risk == "WARNING":
                warning += 1

            elif risk == "SAFE":
                safe += 1

            elif risk == "NO_DEMAND":
                no_demand += 1

            stockouts.append({

                "facility_id": prediction.facility_id,
                "facility_name": facility_name,

                "medicine_id": prediction.medicine_id,
                "medicine_name": medicine_name,

                "available_stock": prediction.available_stock,

                "average_daily_demand": (
                    prediction.average_daily_demand
                ),

                "days_of_stock": prediction.days_of_stock,

                "predicted_stockout_date": (
                    prediction.predicted_stockout_date
                ),

                "risk_level": prediction.risk_level

            })

        return {

            "success": True,

            "data_source": "PostgreSQL",

            "requested_by": current_user.role,

            "total_records": len(stockouts),

            "risk_summary": {

                "critical": critical,
                "warning": warning,
                "safe": safe,
                "no_demand": no_demand

            },

            "stockouts": stockouts

        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Stockout API error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve stockout intelligence."
        )


# ============================================================
# GET CRITICAL STOCKOUT ALERTS
# ============================================================

@router.get("/critical")
def get_critical_stockouts(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*STOCKOUT_ACCESS_ROLES)
    )

):

    try:

        # Build critical stockout query.

        query = (
            db.query(
                StockoutPrediction,
                Facility.name.label("facility_name"),
                Medicine.name.label("medicine_name")
            )
            .join(
                Facility,
                StockoutPrediction.facility_id == Facility.id
            )
            .join(
                Medicine,
                StockoutPrediction.medicine_id == Medicine.id
            )
            .filter(
                StockoutPrediction.risk_level == "CRITICAL"
            )
        )

        # Restrict facility pharmacists to assigned facility.

        query = apply_facility_access(
            query,
            current_user,
            None
        )

        results = (
            query
            .order_by(
                StockoutPrediction.days_of_stock.asc()
            )
            .all()
        )

        alerts = []

        for prediction, facility_name, medicine_name in results:

            alerts.append({

                "facility_id": prediction.facility_id,
                "facility_name": facility_name,

                "medicine_id": prediction.medicine_id,
                "medicine_name": medicine_name,

                "available_stock": prediction.available_stock,

                "average_daily_demand": (
                    prediction.average_daily_demand
                ),

                "days_of_stock": prediction.days_of_stock,

                "predicted_stockout_date": (
                    prediction.predicted_stockout_date
                ),

                "risk_level": prediction.risk_level,

                "alert": (
                    "URGENT: Immediate replenishment required"
                )

            })

        return {

            "success": True,

            "requested_by": current_user.role,

            "total_critical_alerts": len(alerts),

            "alerts": alerts

        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Critical stockout API error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve critical stockout alerts."
        )