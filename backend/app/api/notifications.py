import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import case, func, text

from app.database import get_db
from app.models.models import Notification
from app.services.security import get_current_user, require_roles, require_write_roles


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/notifications",
    tags=["Notification & Alert System"]
)

ALL_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)

DISTRICT_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST"
)

PROCUREMENT_PREFIX = "Procurement Required:"


# --------------------------------------------------
# AUTHORIZATION HELPERS
# --------------------------------------------------

def apply_notification_scope(query, current_user):
    """
    Apply notification visibility rules based on user role.
    """

    role = current_user.role

    if role in ("DISTRICT_ADMIN", "DISTRICT_PHARMACIST"):
        return query

    if role == "FACILITY_PHARMACIST":

        if not current_user.facility_id:
            raise HTTPException(
                status_code=403,
                detail="Your account is not assigned to a facility."
            )

        return query.filter(
            Notification.facility_id == current_user.facility_id
        )

    if role == "PROCUREMENT_OFFICER":

        return query.filter(
            Notification.title.startswith(PROCUREMENT_PREFIX)
        )

    raise HTTPException(
        status_code=403,
        detail="You are not authorized to access notifications."
    )


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def format_number(value, decimals=1):
    """Format numeric values safely."""

    try:
        return f"{float(value):.{decimals}f}"

    except (TypeError, ValueError):
        return "0"


def create_notification(
    db: Session,
    title: str,
    message: str,
    severity: str,
    facility_id: Optional[str] = None,
    medicine_id: Optional[str] = None
):
    """Create a notification."""

    notification = Notification(
        facility_id=facility_id,
        medicine_id=medicine_id,
        title=title,
        message=message,
        severity=severity,
        channel="IN_APP",
        is_read=False
    )

    db.add(notification)

    return notification


def notification_signature(notification):

    return (
        notification.title,
        notification.message,
        notification.facility_id,
        notification.medicine_id,
        notification.severity
    )


def sync_notification_category(
    db: Session,
    title_prefix: str,
    desired_alerts: list
):
    """
    Synchronise current alerts with existing unread notifications.
    """

    existing = (
        db.query(Notification)
        .filter(
            Notification.title.startswith(title_prefix),
            Notification.is_read.is_(False)
        )
        .order_by(Notification.created_at.desc())
        .all()
    )

    desired_map = {}

    for alert in desired_alerts:

        signature = (
            alert["title"],
            alert["message"],
            alert["facility_id"],
            alert["medicine_id"],
            alert["severity"]
        )

        desired_map[signature] = alert

    retained_signatures = set()

    for notification in existing:

        signature = notification_signature(notification)

        if (
            signature in desired_map
            and signature not in retained_signatures
        ):

            retained_signatures.add(signature)

        else:

            notification.is_read = True

    newly_created = 0

    for signature, alert in desired_map.items():

        if signature not in retained_signatures:

            create_notification(
                db=db,
                title=alert["title"],
                message=alert["message"],
                severity=alert["severity"],
                facility_id=alert["facility_id"],
                medicine_id=alert["medicine_id"]
            )

            newly_created += 1

    return newly_created


# --------------------------------------------------
# 1. GENERATE AUTOMATIC NOTIFICATIONS
# --------------------------------------------------

@router.post("/generate")
def generate_notifications(
    db: Session = Depends(get_db),
    current_user=Depends(require_write_roles(*DISTRICT_ROLES))
):

    try:

        desired = {
            "stockout": [],
            "expiry": [],
            "transfer": [],
            "procurement": []
        }

        # STOCKOUT ALERTS

        stockouts = db.execute(text("""
            SELECT
                sp.facility_id,
                sp.medicine_id,
                f.name AS facility_name,
                m.name AS medicine_name,
                sp.days_of_stock,
                sp.risk_level
            FROM stockout_predictions sp
            JOIN facilities f
                ON f.id = sp.facility_id
            JOIN medicines m
                ON m.id = sp.medicine_id
            WHERE sp.risk_level = 'CRITICAL'
        """)).mappings().all()

        for row in stockouts:

            title = f"Critical Stockout: {row['medicine_name']}"

            days = format_number(row["days_of_stock"])

            message = (
                f"{row['facility_name']} has only "
                f"{days} days of "
                f"{row['medicine_name']} stock remaining."
            )

            desired["stockout"].append({
                "title": title,
                "message": message,
                "severity": "CRITICAL",
                "facility_id": row["facility_id"],
                "medicine_id": row["medicine_id"]
            })

        # EXPIRY ALERTS

        expiry_records = db.execute(text("""
            SELECT
                ei.facility_id,
                ei.medicine_id,
                f.name AS facility_name,
                m.name AS medicine_name,
                ei.days_to_expiry,

                COALESCE(
                    NULLIF(ei.recommendation, ''),
                    'REVIEW_BATCH'
                ) AS recommended_action

            FROM expiry_intelligence ei

            JOIN facilities f
                ON f.id = ei.facility_id

            JOIN medicines m
                ON m.id = ei.medicine_id

            WHERE ei.expiry_risk = 'HIGH'
        """)).mappings().all()

        for row in expiry_records:

            title = f"Expiry Risk: {row['medicine_name']}"

            message = (
                f"{row['facility_name']} has a high expiry risk "
                f"for {row['medicine_name']}. "
                f"Expiry in {row['days_to_expiry']} days. "
                f"Recommended action: {row['recommended_action']}."
            )

            desired["expiry"].append({
                "title": title,
                "message": message,
                "severity": "WARNING",
                "facility_id": row["facility_id"],
                "medicine_id": row["medicine_id"]
            })

        # PENDING TRANSFER ALERTS

        transfers = db.execute(text("""
            SELECT
                proposal_id,
                donor_facility_id,
                recipient_facility_id,
                medicine_id,
                medicine_name,
                proposed_quantity,
                recipient_facility_name

            FROM transfer_proposals

            WHERE status = 'PENDING_APPROVAL'
        """)).mappings().all()

        for row in transfers:

            title = (
                f"Transfer Approval Required: "
                f"{row['medicine_name']}"
            )

            quantity = format_number(
                row["proposed_quantity"], 0
            )

            message = (
                f"{quantity} units of "
                f"{row['medicine_name']} are proposed for transfer "
                f"to {row['recipient_facility_name']}. "
                f"Proposal ID: {row['proposal_id']}."
            )

            desired["transfer"].append({
                "title": title,
                "message": message,
                "severity": "INFO",
                "facility_id": row["recipient_facility_id"],
                "medicine_id": row["medicine_id"]
            })

        # PROCUREMENT ALERTS

        procurement_records = db.execute(text("""
            SELECT
                facility_id,
                medicine_id,
                facility_name,
                medicine_name,
                recommended_order_quantity

            FROM procurement_recommendations

            WHERE procurement_status = 'REORDER_NOW'
              AND recommended_order_quantity > 0
        """)).mappings().all()

        for row in procurement_records:

            title = (
                f"Procurement Required: "
                f"{row['medicine_name']}"
            )

            quantity = format_number(
                row["recommended_order_quantity"], 0
            )

            message = (
                f"{row['facility_name']} requires "
                f"{quantity} units of "
                f"{row['medicine_name']} according to "
                f"the procurement plan."
            )

            desired["procurement"].append({
                "title": title,
                "message": message,
                "severity": "WARNING",
                "facility_id": row["facility_id"],
                "medicine_id": row["medicine_id"]
            })

        # SYNCHRONISE NOTIFICATIONS

        generated = {
            "stockout_alerts": sync_notification_category(
                db,
                "Critical Stockout:",
                desired["stockout"]
            ),

            "expiry_alerts": sync_notification_category(
                db,
                "Expiry Risk:",
                desired["expiry"]
            ),

            "transfer_alerts": sync_notification_category(
                db,
                "Transfer Approval Required:",
                desired["transfer"]
            ),

            "procurement_alerts": sync_notification_category(
                db,
                PROCUREMENT_PREFIX,
                desired["procurement"]
            )
        }

        db.commit()

        return {
            "success": True,
            "message": "Notification generation and synchronisation completed.",
            "generated": generated,
            "total_new_notifications": sum(generated.values()),
            "active_alerts": {
                "stockout": len(desired["stockout"]),
                "expiry": len(desired["expiry"]),
                "transfers": len(desired["transfer"]),
                "procurement": len(desired["procurement"])
            }
        }

    except HTTPException:
        raise

    except Exception:

        db.rollback()

        logger.exception("Notification generation failed")

        raise HTTPException(
            status_code=500,
            detail="Notification generation failed. Check server logs."
        )


# --------------------------------------------------
# 2. GET NOTIFICATIONS
# --------------------------------------------------

@router.get("/")
def get_notifications(
    unread_only: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*ALL_ROLES))
):

    query = db.query(Notification)

    query = apply_notification_scope(query, current_user)

    if unread_only:

        query = query.filter(
            Notification.is_read.is_(False)
        )

    notifications = (
        query
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "total": len(notifications),

        "data": [
            {
                "id": item.id,
                "facility_id": item.facility_id,
                "medicine_id": item.medicine_id,
                "title": item.title,
                "message": item.message,
                "severity": item.severity,
                "channel": item.channel,
                "is_read": item.is_read,
                "created_at": item.created_at
            }

            for item in notifications
        ]
    }


# --------------------------------------------------
# 3. NOTIFICATION SUMMARY
# --------------------------------------------------

@router.get("/summary")
def notification_summary(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(*ALL_ROLES))
):

    scoped_query = apply_notification_scope(
        db.query(Notification),
        current_user
    )

    is_unread = Notification.is_read.is_(False)

    row = scoped_query.with_entities(
        func.count(Notification.id).label("total"),
        func.coalesce(
            func.sum(case((is_unread, 1), else_=0)),
            0,
        ).label("unread"),
        func.coalesce(
            func.sum(
                case(
                    ((is_unread & (Notification.severity == "CRITICAL")), 1),
                    else_=0,
                )
            ),
            0,
        ).label("critical"),
        func.coalesce(
            func.sum(
                case(
                    ((is_unread & (Notification.severity == "WARNING")), 1),
                    else_=0,
                )
            ),
            0,
        ).label("warning"),
        func.coalesce(
            func.sum(
                case(
                    ((is_unread & (Notification.severity == "INFO")), 1),
                    else_=0,
                )
            ),
            0,
        ).label("info"),
    ).one()

    return {
        "success": True,
        "total_notifications": int(row.total or 0),
        "unread_notifications": int(row.unread or 0),
        "critical_unread": int(row.critical or 0),
        "warning_unread": int(row.warning or 0),
        "info_unread": int(row.info or 0),
    }


# --------------------------------------------------
# 4. MARK ONE NOTIFICATION AS READ
# --------------------------------------------------

@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_write_roles(*ALL_ROLES))
):

    query = apply_notification_scope(
        db.query(Notification),
        current_user
    )

    notification = query.filter(
        Notification.id == notification_id
    ).first()

    if not notification:

        raise HTTPException(
            status_code=404,
            detail="Notification not found."
        )

    notification.is_read = True

    db.commit()

    return {
        "success": True,
        "message": "Notification marked as read.",
        "notification_id": notification_id
    }


# --------------------------------------------------
# 5. MARK ALL NOTIFICATIONS AS READ
# --------------------------------------------------

@router.patch("/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user=Depends(require_write_roles(*ALL_ROLES))
):

    query = apply_notification_scope(
        db.query(Notification),
        current_user
    )

    updated = query.filter(
        Notification.is_read.is_(False)
    ).update(
        {Notification.is_read: True},
        synchronize_session=False
    )

    db.commit()

    return {
        "success": True,
        "message": "All accessible notifications marked as read.",
        "updated_count": updated
    }