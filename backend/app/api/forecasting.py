from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from pathlib import Path

from app.database import get_db
from app.config import DATA_DIR
from app.models.models import User
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/forecasts",
    tags=["Demand Forecasting"]
)


# ============================================================
# ACCESS CONTROL
# ============================================================

FORECAST_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


# ============================================================
# 1. GET DEMAND FORECASTS
# ============================================================

@router.get("/")
def get_forecasts(
    facility_id: str = Query(default=None, max_length=30),
    medicine_id: str = Query(default=None, max_length=30),
    model_used: str = Query(default=None, max_length=50),
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*FORECAST_ACCESS_ROLES)
    )
):

    try:
        conditions = []
        params = {"limit": limit}

        # Facility-level access restriction

        if current_user.role == "FACILITY_PHARMACIST":

            if not current_user.facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility."
                )

            if (
                facility_id
                and facility_id != current_user.facility_id
            ):
                raise HTTPException(
                    status_code=403,
                    detail="You can only access forecasts for your assigned facility."
                )

            conditions.append(
                "facility_id = :facility_id"
            )

            params["facility_id"] = current_user.facility_id

        elif facility_id:
            conditions.append(
                "facility_id = :facility_id"
            )

            params["facility_id"] = facility_id

        if medicine_id:
            conditions.append(
                "medicine_id = :medicine_id"
            )

            params["medicine_id"] = medicine_id

        if model_used:
            conditions.append(
                "model_used = :model_used"
            )

            params["model_used"] = model_used

        where_clause = ""

        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        query = f"""
            SELECT *
            FROM demand_forecasts
            {where_clause}
            ORDER BY facility_id, medicine_id, forecast_date
            LIMIT :limit
        """

        result = db.execute(
            text(query),
            params
        )

        records = [
            dict(row)
            for row in result.mappings()
        ]

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_returned": len(records),
            "forecasts": records
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Forecast retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve demand forecasts."
        )


# ============================================================
# 2. GET FORECAST MODEL COMPARISON
# ============================================================

@router.get("/models/comparison")
def get_model_comparison(
    current_user: User = Depends(
        require_roles(*FORECAST_ACCESS_ROLES)
    )
):

    if current_user.role == "FACILITY_PHARMACIST" and not current_user.facility_id:
        raise HTTPException(
            status_code=403,
            detail="Your account is not assigned to a facility."
        )

    file_path = Path(DATA_DIR) / "forecast_model_comparison.csv"

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Forecast model comparison data is unavailable."
        )

    import pandas as pd

    try:
        df = pd.read_csv(file_path)

        if current_user.role == "FACILITY_PHARMACIST":
            if "facility_id" in df.columns:
                df = df[df["facility_id"].astype(str) == str(current_user.facility_id)]
            else:
                df = df.iloc[0:0]

        if df.empty:
            return {
                "success": True,
                "requested_by": current_user.role,
                "total_models": 0,
                "model_comparison": []
            }

        df = df.astype(object).where(
            pd.notnull(df),
            None
        )

        return {
            "success": True,
            "requested_by": current_user.role,
            "total_models": len(df),
            "model_comparison": df.to_dict(
                orient="records"
            )
        }

    except pd.errors.EmptyDataError:

        raise HTTPException(
            status_code=400,
            detail="Forecast model comparison data is empty."
        )

    except Exception as error:

        print(f"Model comparison error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve forecast model comparison."
        )


# ============================================================
# 3. GET FORECAST SUMMARY
# ============================================================

@router.get("/summary")
def get_forecast_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*FORECAST_ACCESS_ROLES)
    )
):

    try:

        if current_user.role == "FACILITY_PHARMACIST":

            if not current_user.facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility."
                )

            result = db.execute(
                text("""
                    SELECT
                        COUNT(*) AS total_forecasts,
                        COUNT(DISTINCT facility_id) AS facilities_covered,
                        COUNT(DISTINCT medicine_id) AS medicines_covered,
                        COUNT(DISTINCT model_used) AS models_used
                    FROM demand_forecasts
                    WHERE facility_id = :facility_id
                """),
                {
                    "facility_id": current_user.facility_id
                }
            )

        else:

            result = db.execute(
                text("""
                    SELECT
                        COUNT(*) AS total_forecasts,
                        COUNT(DISTINCT facility_id) AS facilities_covered,
                        COUNT(DISTINCT medicine_id) AS medicines_covered,
                        COUNT(DISTINCT model_used) AS models_used
                    FROM demand_forecasts
                """)
            )

        summary = dict(result.mappings().first())

        return {
            "success": True,
            "requested_by": current_user.role,
            "forecast_summary": summary,
            "forecast_horizon_days": 30
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Forecast summary error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve forecast summary."
        )