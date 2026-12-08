from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.models.models import User
from app.services.rate_limit import SlidingWindowRateLimiter, get_int_env
from app.services.security import require_roles
from app.services.ai_service import generate_ai_explanation


router = APIRouter(
    prefix="/api/ai",
    tags=["AI Intelligence"]
)

DEFAULT_AI_RATE_LIMIT_MAX_REQUESTS = 30
DEFAULT_AI_RATE_LIMIT_WINDOW_SECONDS = 60

_ai_rate_limiter = SlidingWindowRateLimiter()


def clear_ai_rate_limit() -> None:
    """Clear in-memory AI explanation rate-limit buckets."""
    _ai_rate_limiter.clear()


def _enforce_ai_rate_limit(user_id: str) -> None:
    max_requests = get_int_env("AI_RATE_LIMIT_MAX_REQUESTS", DEFAULT_AI_RATE_LIMIT_MAX_REQUESTS)
    window_seconds = get_int_env("AI_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_AI_RATE_LIMIT_WINDOW_SECONDS)
    _ai_rate_limiter.enforce(
        limits=((f"ai_user:{user_id}", max_requests),),
        window_seconds=window_seconds,
        detail="Too many AI explanation requests. Please try again shortly.",
    )


# ============================================================
# ACCESS CONTROL
# ============================================================

AI_ACCESS_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


# ============================================================
# REQUEST VALIDATION
# ============================================================

class ExplanationRequest(BaseModel):

    category: str = Field(
        min_length=1,
        max_length=30
    )

    facility_id: str | None = Field(
        default=None,
        max_length=30
    )

    medicine_id: str | None = Field(
        default=None,
        max_length=30
    )

    proposal_id: str | None = Field(
        default=None,
        max_length=50
    )


# ============================================================
# AI EXPLANATION
# ============================================================

@router.post("/explain")
def explain_operational_data(
    request: ExplanationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*AI_ACCESS_ROLES)
    )
):

    category = request.category.strip().lower()

    supported_categories = {"stockout", "expiry", "transfer", "procurement"}
    if category not in supported_categories:
        raise HTTPException(
            status_code=400,
            detail=(
                "Supported categories: stockout, expiry, "
                "transfer, procurement."
            )
        )

    if current_user.role == "PROCUREMENT_OFFICER" and category != "procurement":
        raise HTTPException(
            status_code=403,
            detail="Procurement officers are only authorized to explain procurement records."
        )

    _enforce_ai_rate_limit(current_user.id)

    configurations = {
        "stockout": {
            "table": "stockout_predictions"
        },
        "expiry": {
            "table": "expiry_intelligence"
        },
        "procurement": {
            "table": "procurement_recommendations"
        }
    }

    parameters = {}

    # ========================================================
    # FACILITY-LEVEL ACCESS
    # ========================================================

    if current_user.role == "FACILITY_PHARMACIST":

        if not current_user.facility_id:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a facility."
            )

        if (
            request.facility_id
            and request.facility_id != current_user.facility_id
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only access your assigned facility."
            )

    # ========================================================
    # TRANSFER EXPLANATION
    # ========================================================

    if category == "transfer":

        if not request.proposal_id:
            raise HTTPException(
                status_code=400,
                detail="proposal_id is required for transfer explanations."
            )

        conditions = [
            "proposal_id = :proposal_id"
        ]

        parameters["proposal_id"] = request.proposal_id

        if current_user.role == "FACILITY_PHARMACIST":

            conditions.append(
                """
                (
                    donor_facility_id = :facility_id
                    OR recipient_facility_id = :facility_id
                )
                """
            )

            parameters["facility_id"] = current_user.facility_id

        elif request.facility_id:

            conditions.append(
                """
                (
                    donor_facility_id = :facility_id
                    OR recipient_facility_id = :facility_id
                )
                """
            )

            parameters["facility_id"] = request.facility_id

        query = text(
            """
            SELECT *
            FROM transfer_proposals
            WHERE
            """ + " AND ".join(conditions) + """
            LIMIT 1
            """
        )

    # ========================================================
    # STOCKOUT / EXPIRY / PROCUREMENT EXPLANATION
    # ========================================================

    elif category in configurations:

        table = configurations[category]["table"]

        conditions = []

        if current_user.role == "FACILITY_PHARMACIST":

            conditions.append(
                "facility_id = :facility_id"
            )

            parameters["facility_id"] = current_user.facility_id

        elif request.facility_id:

            conditions.append(
                "facility_id = :facility_id"
            )

            parameters["facility_id"] = request.facility_id

        if request.medicine_id:

            conditions.append(
                "medicine_id = :medicine_id"
            )

            parameters["medicine_id"] = request.medicine_id

        if not conditions:
            raise HTTPException(
                status_code=400,
                detail="Provide facility_id or medicine_id."
            )

        query = text(
            f"""
            SELECT *
            FROM {table}
            WHERE {" AND ".join(conditions)}
            LIMIT 1
            """
        )

    else:

        raise HTTPException(
            status_code=400,
            detail=(
                "Supported categories: stockout, expiry, "
                "transfer, procurement."
            )
        )

    # ========================================================
    # RETRIEVE DATA AND GENERATE EXPLANATION
    # ========================================================

    try:

        result = db.execute(
            query,
            parameters
        ).mappings().first()

        if not result:
            raise HTTPException(
                status_code=404,
                detail="No matching operational record found."
            )

        context = {
            "category": category,
            "record": dict(result)
        }

        explanation = generate_ai_explanation(context)

        if not explanation:
            raise HTTPException(
                status_code=502,
                detail="AI service returned an empty explanation."
            )

        return {
            "success": True,
            "category": category,
            "source": "PostgreSQL",
            "ai_model": "gemini-3.5-flash-lite",
            "requested_by": current_user.role,
            "explanation": explanation
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"AI explanation error: {error}")

        raise HTTPException(
            status_code=502,
            detail="Unable to generate an AI explanation. Please try again."
        )