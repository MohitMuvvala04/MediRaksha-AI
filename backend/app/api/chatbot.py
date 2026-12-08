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
    prefix="/api/chatbot",
    tags=["AI Conversational Chatbot"]
)

DEFAULT_CHATBOT_RATE_LIMIT_MAX_REQUESTS = 20
DEFAULT_CHATBOT_RATE_LIMIT_WINDOW_SECONDS = 60

_chatbot_rate_limiter = SlidingWindowRateLimiter()


def clear_chatbot_rate_limit() -> None:
    """Clear in-memory chatbot rate-limit buckets."""
    _chatbot_rate_limiter.clear()


def _enforce_chatbot_rate_limit(user_id: str) -> None:
    max_requests = get_int_env(
        "CHATBOT_RATE_LIMIT_MAX_REQUESTS",
        DEFAULT_CHATBOT_RATE_LIMIT_MAX_REQUESTS,
    )
    window_seconds = get_int_env(
        "CHATBOT_RATE_LIMIT_WINDOW_SECONDS",
        DEFAULT_CHATBOT_RATE_LIMIT_WINDOW_SECONDS,
    )
    _chatbot_rate_limiter.enforce(
        limits=((f"chatbot_user:{user_id}", max_requests),),
        window_seconds=window_seconds,
        detail="Too many chatbot requests. Please try again shortly.",
    )


ALLOWED_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


# --------------------------------------------------
# DATABASE HELPER
# --------------------------------------------------

def fetch_records(db, query, params=None):
    result = db.execute(text(query), params or {})
    return [dict(row) for row in result.mappings().all()]


# --------------------------------------------------
# INTENT IDENTIFICATION
# --------------------------------------------------

def identify_intent(question):

    q = question.lower()

    # Summary must be checked first.
    # Example: "Give me a summary of critical stockouts"
    if any(word in q for word in [
        "summary",
        "overview",
        "overall",
        "dashboard",
        "district report",
        "district status"
    ]):
        return "summary"

    if any(word in q for word in [
        "stockout",
        "stock out",
        "critical",
        "shortage"
    ]):
        return "stockout"

    if any(word in q for word in [
        "expir",
        "waste",
        "expired"
    ]):
        return "expiry"

    if any(word in q for word in [
        "transfer",
        "redistribut",
        "donor",
        "recipient",
        "approval",
        "approved",
        "pending",
        "rejected"
    ]):
        return "transfer"

    if any(word in q for word in [
        "procurement",
        "reorder",
        "purchase",
        "order"
    ]):
        return "procurement"

    if any(word in q for word in [
        "forecast",
        "demand",
        "prediction"
    ]):
        return "forecast"

    return "general"


# --------------------------------------------------
# FORECAST CONTEXT
# --------------------------------------------------

def get_forecast_context(db, user):

    columns = fetch_records(db, """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
        AND table_name = 'demand_forecasts'
    """)

    available = {row["column_name"] for row in columns}

    preferred = [
        "facility_id",
        "medicine_id",
        "forecast_date",
        "forecast_horizon_day",
        "predicted_demand",
        "model_used",
        "data_type"
    ]

    selected = [
        column for column in preferred
        if column in available
    ]

    if not selected:
        return {
            "message": "Forecast data unavailable."
        }

    query = (
        "SELECT "
        + ", ".join(selected)
        + " FROM demand_forecasts"
    )

    params = {}

    if user.role == "FACILITY_PHARMACIST":
        query += " WHERE facility_id = :facility_id"
        params["facility_id"] = user.facility_id

    query += " LIMIT 30"

    return fetch_records(db, query, params)


# --------------------------------------------------
# STOCKOUT + RELATED TRANSFER INTELLIGENCE
# --------------------------------------------------

def get_stockout_context(db, user):

    stockout_filter = ""
    params = {}

    if user.role == "FACILITY_PHARMACIST":
        stockout_filter = """
            AND sp.facility_id = :facility_id
        """
        params["facility_id"] = user.facility_id

    stockouts = fetch_records(db, """
        SELECT
            sp.facility_id,
            f.name AS facility_name,
            f.area AS facility_area,
            sp.medicine_id,
            m.name AS medicine_name,
            sp.available_stock,
            sp.average_daily_demand,
            sp.days_of_stock,
            sp.predicted_stockout_date,
            sp.risk_level

        FROM stockout_predictions sp

        JOIN facilities f
            ON sp.facility_id = f.id

        JOIN medicines m
            ON sp.medicine_id = m.id

        WHERE sp.risk_level IN ('CRITICAL', 'WARNING')
    """ + stockout_filter + """
        ORDER BY sp.days_of_stock ASC
        LIMIT 30
    """, params)

    transfer_filter = ""
    transfer_params = {}

    if user.role == "FACILITY_PHARMACIST":
        transfer_filter = """
            AND (
                donor_facility_id = :facility_id
                OR recipient_facility_id = :facility_id
            )
        """

        transfer_params["facility_id"] = user.facility_id

    transfers = fetch_records(db, """
        SELECT
            proposal_id,
            donor_facility_id,
            donor_facility_name,
            recipient_facility_id,
            recipient_facility_name,
            medicine_id,
            medicine_name,
            batch_id,
            proposed_quantity,
            donor_remaining_stock,
            recipient_days_after_transfer,
            distance_km,
            travel_time_hours,
            arrival_date,
            expiry_date,
            status,
            reason

        FROM transfer_proposals

        WHERE status IN (
            'APPROVED',
            'PENDING_APPROVAL'
        )
    """ + transfer_filter + """
        ORDER BY generated_date DESC
        LIMIT 50
    """, transfer_params)

    return {
        "stockout_records": stockouts,

        "related_transfer_records": transfers,

        "important_instruction": (
            "Match transfers using recipient_facility_id "
            "and medicine_id. Clearly distinguish approved "
            "transfers from pending proposals. Approving a "
            "transfer immediately deducts the quantity from "
            "the donor inventory batch and creates a new "
            "inventory batch at the recipient facility. "
            "Approved quantities are already reflected in "
            "inventory. Do not double-count approved transfers. "
            "There is no separate shipment or physical receipt "
            "workflow."
        )
    }


# --------------------------------------------------
# EXPIRY INTELLIGENCE
# --------------------------------------------------

def get_expiry_context(db, user):

    query = """
        SELECT
            ei.facility_id,
            f.name AS facility_name,
            ei.medicine_id,
            m.name AS medicine_name,
            ei.batch_id,
            ei.current_quantity,
            ei.daily_demand,
            ei.expiry_date,
            ei.days_to_expiry,
            ei.predicted_expiry_waste,
            ei.expiry_risk,
            ei.recommendation

        FROM expiry_intelligence ei

        JOIN facilities f
            ON ei.facility_id = f.id

        JOIN medicines m
            ON ei.medicine_id = m.id

        WHERE ei.expiry_risk IN ('HIGH', 'MEDIUM')
    """

    params = {}

    if user.role == "FACILITY_PHARMACIST":
        query += """
            AND ei.facility_id = :facility_id
        """

        params["facility_id"] = user.facility_id

    query += """
        ORDER BY ei.days_to_expiry ASC
        LIMIT 30
    """

    return fetch_records(db, query, params)


# --------------------------------------------------
# TRANSFER INTELLIGENCE
# --------------------------------------------------

def get_transfer_context(db, question, user):

    q = question.lower()

    if "approved" in q:
        status_filter = "APPROVED"

    elif "rejected" in q:
        status_filter = "REJECTED"

    elif "pending" in q:
        status_filter = "PENDING_APPROVAL"

    else:
        status_filter = None

    query = """
        SELECT
            proposal_id,
            donor_facility_id,
            donor_facility_name,
            recipient_facility_id,
            recipient_facility_name,
            medicine_id,
            medicine_name,
            batch_id,
            proposed_quantity,
            donor_remaining_stock,
            recipient_days_after_transfer,
            distance_km,
            travel_time_hours,
            arrival_date,
            expiry_date,
            status,
            reason

        FROM transfer_proposals

        WHERE 1 = 1
    """

    params = {}

    if status_filter:
        query += " AND status = :status"
        params["status"] = status_filter

    if user.role == "FACILITY_PHARMACIST":
        query += """
            AND (
                donor_facility_id = :facility_id
                OR recipient_facility_id = :facility_id
            )
        """

        params["facility_id"] = user.facility_id

    query += """
        ORDER BY generated_date DESC
        
    """

    transfers = fetch_records(db, query, params)

    return {
        "transfers": transfers,

        "requested_status": status_filter or "ALL",

        "important_instruction": (
            "APPROVED transfers immediately update donor "
            "and recipient inventory. PENDING_APPROVAL and "
            "REJECTED proposals do not change inventory. "
            "There is no separate shipment tracking or "
            "physical receipt confirmation workflow."
        )
    }


# --------------------------------------------------
# PROCUREMENT INTELLIGENCE
# --------------------------------------------------

def get_procurement_context(db, user):

    query = """
        SELECT
            facility_id,
            facility_name,
            medicine_id,
            medicine_name,
            current_stock,
            average_daily_demand,
            lead_time_days,
            safety_stock_days,
            reorder_point,
            target_stock,
            approved_incoming_transfers,
            approved_outgoing_transfers,
            recommended_order_quantity,
            procurement_status

        FROM procurement_recommendations

        WHERE procurement_status IN (
            'REORDER_NOW',
            'MONITOR'
        )
    """

    params = {}

    if user.role == "FACILITY_PHARMACIST":
        query += """
            AND facility_id = :facility_id
        """

        params["facility_id"] = user.facility_id

    query += """
        ORDER BY recommended_order_quantity DESC
        LIMIT 30
    """

    return fetch_records(db, query, params)


# --------------------------------------------------
# DISTRICT / FACILITY SUMMARY
# --------------------------------------------------

def get_summary_context(db, user):

    # Facility Pharmacist: assigned facility only
    if user.role == "FACILITY_PHARMACIST":

        params = {
            "facility_id": user.facility_id
        }

        return fetch_records(db, """
            SELECT

                (SELECT COUNT(*)
                 FROM stockout_predictions
                 WHERE facility_id = :facility_id
                 AND risk_level = 'CRITICAL')
                    AS critical_stockouts,

                (SELECT COUNT(*)
                 FROM stockout_predictions
                 WHERE facility_id = :facility_id
                 AND risk_level = 'WARNING')
                    AS warning_stockouts,

                (SELECT COUNT(*)
                 FROM expiry_intelligence
                 WHERE facility_id = :facility_id
                 AND expiry_risk = 'HIGH')
                    AS high_expiry_risks,

                (SELECT COUNT(*)
                 FROM transfer_proposals
                 WHERE recipient_facility_id = :facility_id
                 AND status = 'PENDING_APPROVAL')
                    AS pending_incoming_transfers,

                (SELECT COUNT(*)
                 FROM procurement_recommendations
                 WHERE facility_id = :facility_id
                 AND procurement_status = 'REORDER_NOW')
                    AS urgent_procurement_items

        """, params)

    # Procurement Officer: procurement information only
    if user.role == "PROCUREMENT_OFFICER":

        return fetch_records(db, """
            SELECT

                COUNT(*) FILTER (
                    WHERE procurement_status = 'REORDER_NOW'
                ) AS urgent_procurement_items,

                COUNT(*) FILTER (
                    WHERE procurement_status = 'MONITOR'
                ) AS monitor_items,

                COALESCE(
                    SUM(recommended_order_quantity),
                    0
                ) AS total_recommended_order_quantity

            FROM procurement_recommendations
        """)

    # District Admin and District Pharmacist
    return fetch_records(db, """
        SELECT

            (SELECT COUNT(*)
             FROM facilities)
                AS total_facilities,

            (SELECT COUNT(*)
             FROM medicines)
                AS total_medicines,

            (SELECT COUNT(*)
             FROM stockout_predictions
             WHERE risk_level = 'CRITICAL')
                AS critical_stockouts,

            (SELECT COUNT(*)
             FROM stockout_predictions
             WHERE risk_level = 'WARNING')
                AS warning_stockouts,

            (SELECT COUNT(*)
             FROM expiry_intelligence
             WHERE expiry_risk = 'HIGH')
                AS high_expiry_risks,

            (SELECT COUNT(*)
             FROM transfer_proposals
             WHERE status = 'PENDING_APPROVAL')
                AS pending_transfers,

            (SELECT COUNT(*)
             FROM transfer_proposals
             WHERE status = 'APPROVED')
                AS approved_transfers,

            (SELECT COUNT(*)
             FROM transfer_proposals
             WHERE status = 'REJECTED')
                AS rejected_transfers,

            (SELECT COUNT(*)
             FROM procurement_recommendations
             WHERE procurement_status = 'REORDER_NOW')
                AS urgent_procurement_items
    """)


# --------------------------------------------------
# INTENT CONTEXT ROUTER
# --------------------------------------------------

def get_context(db, intent, question, user):

    if intent == "stockout":
        return get_stockout_context(db, user)

    if intent == "expiry":
        return get_expiry_context(db, user)

    if intent == "transfer":
        return get_transfer_context(db, question, user)

    if intent == "procurement":
        return get_procurement_context(db, user)

    if intent == "forecast":
        return get_forecast_context(db, user)

    if intent == "summary":
        return get_summary_context(db, user)

    return {
        "message": (
            "I can help with stockouts, expiry risks, "
            "transfers, approvals, procurement, demand "
            "forecasts and district summaries."
        )
    }


# --------------------------------------------------
# CHATBOT API
# --------------------------------------------------

@router.post("/ask")
def ask_chatbot(
    request: ChatRequest,
    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_roles(*ALLOWED_ROLES)
    )
):

    try:

        # Identify user question
        intent = identify_intent(request.question)

        # Procurement Officer restrictions
        if current_user.role == "PROCUREMENT_OFFICER":

            allowed_intents = {
                "procurement",
                "forecast",
                "summary",
                "general"
            }

            if intent not in allowed_intents:

                raise HTTPException(
                    status_code=403,
                    detail=(
                        "You are not authorized to "
                        "access this information."
                    )
                )

        # Facility assignment validation
        if (
            current_user.role == "FACILITY_PHARMACIST"
            and not current_user.facility_id
        ):

            raise HTTPException(
                status_code=403,
                detail=(
                    "No facility is assigned to this account."
                )
            )

        _enforce_chatbot_rate_limit(current_user.id)

        # Fetch authorized database context
        context = get_context(
            db,
            intent,
            request.question,
            current_user
        )

        # AI instructions
        ai_context = {

            "user_question": request.question,

            "identified_topic": intent,

            "user_role": current_user.role,

            "facility_scope": (
                current_user.facility_id
                if current_user.role == "FACILITY_PHARMACIST"
                else "ROLE_AUTHORIZED_SCOPE"
            ),

            "verified_database_records": context,

            "instructions": [

                "Answer the user's question directly.",

                "Use only supplied PostgreSQL records.",

                "Never invent quantities, dates or facilities.",

                "Respect the user's role and facility access.",

                "Never reveal information outside supplied records.",

                "Clearly distinguish pending, approved and rejected transfers.",

                "For stockout questions, examine related transfer records.",

                "Match transfers using facility ID and medicine ID.",

                "Approving a transfer immediately updates inventory.",

                "Approved transfer quantities are already reflected in inventory.",

                "Never describe approved transfers as in transit.",

                "There is no separate shipment or physical receipt workflow.",

                "Do not double-count approved transfer quantities.",

                "Pending proposals have not changed inventory.",

                "Rejected proposals have not changed inventory.",

                "Do not claim a transfer was executed unless its status is APPROVED.",

                "Explain technical terms in simple language.",

                "Mention when information is unavailable.",

                "Provide actionable recommendations only when supported by records.",

                "Clearly distinguish database facts from recommendations.",

                "Check matching approved transfers before claiming a stockout is unresolved.",

                "Do not claim a transfer resolves a different medicine's stockout.",

                "Use the latest stockout prediction records as the source of current status.",

                "For summary questions, summarize only the supplied summary records.",

                "Do not invent individual facility details when only aggregate counts are available."

            ]
        }

        # Generate AI answer
        answer = generate_ai_explanation(ai_context)

        return {

            "success": True,

            "question": request.question,

            "identified_topic": intent,

            "source": "PostgreSQL",

            "ai_model": "gemini-3.5-flash-lite",

            "answer": answer

        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Chatbot error: {error}")

        raise HTTPException(
            status_code=500,
            detail=(
                "Chatbot request failed. "
                "Please check the backend terminal."
            )
        )