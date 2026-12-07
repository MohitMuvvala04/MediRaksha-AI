from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from pydantic import BaseModel, Field, ConfigDict, field_validator

from app.database import get_db
from app.models.models import User
from app.services.security import require_roles
from app.services.inventory_refresh import refresh_inventory_intelligence


router = APIRouter(
    prefix="/api/approvals",
    tags=["Transfer Approval Workflow"]
)

WAREHOUSE_RESERVE_PERCENT = 0.30

APPROVAL_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST"
)


# ============================================================
# REQUEST MODELS
# ============================================================

class ApprovalRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    approved_by: str | None = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    comments: str | None = Field(
        default=None,
        max_length=1000
    )

    @field_validator("comments")
    @classmethod
    def validate_comments(cls, value):
        if value is not None and not value.strip():
            raise ValueError("Comments cannot be empty.")
        return value


class RejectionRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    rejected_by: str | None = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    comments: str = Field(
        ...,
        min_length=2,
        max_length=1000
    )


# ============================================================
# 1. APPROVE TRANSFER
# ============================================================

@router.post("/{proposal_id}/approve")
def approve_transfer(
    proposal_id: str,
    request: ApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*APPROVAL_ROLES))
):

    try:

        # 1. Lock proposal to prevent duplicate approvals.

        proposal = db.execute(
            text("""
                SELECT *
                FROM transfer_proposals
                WHERE proposal_id = :proposal_id
                FOR UPDATE
            """),
            {"proposal_id": proposal_id}
        ).mappings().first()

        if not proposal:
            raise HTTPException(
                status_code=404,
                detail="Transfer proposal not found."
            )

        if proposal["status"] != "PENDING_APPROVAL":
            raise HTTPException(
                status_code=409,
                detail=f"Proposal is already {proposal['status']}."
            )

        # 2. Extract proposal information.

        quantity = float(proposal["proposed_quantity"])

        batch_id = proposal["batch_id"]
        donor_id = proposal["donor_facility_id"]
        recipient_id = proposal["recipient_facility_id"]
        medicine_id = proposal["medicine_id"]

        if quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid transfer quantity."
            )

        if donor_id == recipient_id:
            raise HTTPException(
                status_code=400,
                detail="Donor and recipient cannot be the same facility."
            )

        # 3. Lock donor facility.

        donor_facility = db.execute(
            text("""
                SELECT id, type
                FROM facilities
                WHERE id = :facility_id
                FOR UPDATE
            """),
            {"facility_id": donor_id}
        ).mappings().first()

        if not donor_facility:
            raise HTTPException(
                status_code=404,
                detail="Donor facility not found."
            )

        # 4. Lock donor inventory batch.

        donor_batch = db.execute(
            text("""
                SELECT *
                FROM inventory_batches
                WHERE batch_id = :batch_id
                  AND facility_id = :donor_id
                  AND medicine_id = :medicine_id
                FOR UPDATE
            """),
            {
                "batch_id": batch_id,
                "donor_id": donor_id,
                "medicine_id": medicine_id
            }
        ).mappings().first()

        if not donor_batch:
            raise HTTPException(
                status_code=404,
                detail="Donor inventory batch not found."
            )

        if donor_batch["expiry_date"] <= date.today():
            raise HTTPException(
                status_code=400,
                detail="Cannot transfer an expired medicine batch."
            )

        available_quantity = float(donor_batch["quantity"])

        if available_quantity < quantity:
            raise HTTPException(
                status_code=409,
                detail="Insufficient stock in the donor batch."
            )

        # 5. Calculate donor stock.

        donor_total = db.execute(
            text("""
                SELECT COALESCE(SUM(quantity), 0)
                FROM inventory_batches
                WHERE facility_id = :donor_id
                  AND medicine_id = :medicine_id
                  AND expiry_date > CURRENT_DATE
            """),
            {
                "donor_id": donor_id,
                "medicine_id": medicine_id
            }
        ).scalar()

        donor_total = float(donor_total or 0)

        remaining_total = donor_total - quantity

        facility_type = str(donor_facility["type"]).lower()

        # 6. Protect warehouse safety reserve.

        if "warehouse" in facility_type:

            approved_outgoing = db.execute(
                text("""
                    SELECT COALESCE(SUM(proposed_quantity), 0)
                    FROM transfer_proposals
                    WHERE donor_facility_id = :donor_id
                      AND medicine_id = :medicine_id
                      AND status = 'APPROVED'
                """),
                {
                    "donor_id": donor_id,
                    "medicine_id": medicine_id
                }
            ).scalar()

            approved_outgoing = float(approved_outgoing or 0)

            original_stock_baseline = (
                donor_total + approved_outgoing
            )

            required_reserve = (
                original_stock_baseline
                * WAREHOUSE_RESERVE_PERCENT
            )

            if remaining_total < required_reserve:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Transfer rejected. Warehouse must retain "
                        f"at least {required_reserve:.2f} units "
                        f"as protected reserve."
                    )
                )

        # 7. Deduct donor inventory.

        update_result = db.execute(
            text("""
                UPDATE inventory_batches
                SET quantity = quantity - :quantity
                WHERE batch_id = :batch_id
                  AND facility_id = :donor_id
                  AND medicine_id = :medicine_id
                  AND quantity >= :quantity
            """),
            {
                "quantity": quantity,
                "batch_id": batch_id,
                "donor_id": donor_id,
                "medicine_id": medicine_id
            }
        )

        if update_result.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Inventory changed. Please refresh and try again."
            )

        # 8. Generate unique recipient batch ID.

        recipient_batch_id = f"{batch_id}-TR-{proposal_id}"

        existing_batch = db.execute(
            text("""
                SELECT batch_id
                FROM inventory_batches
                WHERE batch_id = :new_batch_id
            """),
            {"new_batch_id": recipient_batch_id}
        ).first()

        if existing_batch:
            raise HTTPException(
                status_code=409,
                detail="Recipient batch for this transfer already exists."
            )

        # 9. Insert inventory into recipient facility.

        db.execute(
            text("""
                INSERT INTO inventory_batches (
                    batch_id,
                    facility_id,
                    medicine_id,
                    quantity,
                    expiry_date,
                    received_date
                )
                VALUES (
                    :batch_id,
                    :recipient_id,
                    :medicine_id,
                    :quantity,
                    :expiry_date,
                    CURRENT_DATE
                )
            """),
            {
                "batch_id": recipient_batch_id,
                "recipient_id": recipient_id,
                "medicine_id": medicine_id,
                "quantity": quantity,
                "expiry_date": donor_batch["expiry_date"]
            }
        )

        # 10. Update proposal status conditionally.

        status_result = db.execute(
            text("""
                UPDATE transfer_proposals
                SET status = 'APPROVED'
                WHERE proposal_id = :proposal_id
                  AND status = 'PENDING_APPROVAL'
            """),
            {"proposal_id": proposal_id}
        )

        if status_result.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Proposal status changed. Approval cancelled."
            )

        # 11. Record authenticated approver.

        db.execute(
            text("""
                INSERT INTO approval_history (
                    proposal_id,
                    action,
                    approved_by,
                    comments
                )
                VALUES (
                    :proposal_id,
                    'APPROVED',
                    :approved_by,
                    :comments
                )
            """),
            {
                "proposal_id": proposal_id,
                "approved_by": current_user.full_name,
                "comments": request.comments
            }
        )

        # 12. Notify recipient facility.

        db.execute(
            text("""
                INSERT INTO notifications (
                    facility_id,
                    medicine_id,
                    title,
                    message,
                    severity,
                    channel,
                    is_read
                )
                VALUES (
                    :facility_id,
                    :medicine_id,
                    :title,
                    :message,
                    'INFO',
                    'IN_APP',
                    FALSE
                )
            """),
            {
                "facility_id": recipient_id,
                "medicine_id": medicine_id,
                "title": "Medicine Transfer Approved",
                "message": (
                    f"{quantity} units of "
                    f"{proposal['medicine_name']} "
                    f"have been approved for transfer."
                )
            }
        )

        # 13. Refresh inventory intelligence.

        refresh_result = refresh_inventory_intelligence(db)

        # 14. Commit all operations together.

        db.commit()

        return {
            "success": True,
            "message": (
                "Transfer approved. Inventory and intelligence "
                "successfully refreshed."
            ),
            "proposal_id": proposal_id,
            "original_batch_id": batch_id,
            "recipient_batch_id": recipient_batch_id,
            "quantity_transferred": quantity,
            "donor_facility": donor_id,
            "recipient_facility": recipient_id,
            "donor_remaining_stock": remaining_total,
            "approved_by": current_user.full_name,
            "approver_role": current_user.role,
            "status": "APPROVED",
            "intelligence_refresh": refresh_result
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        print(f"Approval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Transfer approval failed. Check backend terminal."
        )


# ============================================================
# 2. REJECT TRANSFER
# ============================================================

@router.post("/{proposal_id}/reject")
def reject_transfer(
    proposal_id: str,
    request: RejectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*APPROVAL_ROLES))
):

    try:

        # 1. Lock proposal.

        proposal = db.execute(
            text("""
                SELECT *
                FROM transfer_proposals
                WHERE proposal_id = :proposal_id
                FOR UPDATE
            """),
            {"proposal_id": proposal_id}
        ).mappings().first()

        if not proposal:
            raise HTTPException(
                status_code=404,
                detail="Transfer proposal not found."
            )

        if proposal["status"] != "PENDING_APPROVAL":
            raise HTTPException(
                status_code=409,
                detail=f"Proposal is already {proposal['status']}."
            )

        # 2. Update proposal status.

        status_result = db.execute(
            text("""
                UPDATE transfer_proposals
                SET status = 'REJECTED'
                WHERE proposal_id = :proposal_id
                  AND status = 'PENDING_APPROVAL'
            """),
            {"proposal_id": proposal_id}
        )

        if status_result.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Proposal status changed. Rejection cancelled."
            )

        # 3. Record authenticated rejector.

        db.execute(
            text("""
                INSERT INTO approval_history (
                    proposal_id,
                    action,
                    approved_by,
                    comments
                )
                VALUES (
                    :proposal_id,
                    'REJECTED',
                    :rejected_by,
                    :comments
                )
            """),
            {
                "proposal_id": proposal_id,
                "rejected_by": current_user.full_name,
                "comments": request.comments
            }
        )

        # 4. Commit transaction.

        db.commit()

        return {
            "success": True,
            "message": "Transfer proposal rejected.",
            "proposal_id": proposal_id,
            "rejected_by": current_user.full_name,
            "rejector_role": current_user.role,
            "status": "REJECTED"
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        print(f"Rejection error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Transfer rejection failed. Check backend terminal."
        )


# ============================================================
# 3. APPROVAL HISTORY
# ============================================================

@router.get("/history")
def get_approval_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*APPROVAL_ROLES))
):

    try:

        result = db.execute(
            text("""
                SELECT
                    a.id,
                    a.proposal_id,
                    a.action,
                    a.approved_by,
                    a.comments,
                    a.created_at,
                    t.medicine_name,
                    t.proposed_quantity,
                    t.donor_facility_name,
                    t.recipient_facility_name

                FROM approval_history a

                JOIN transfer_proposals t
                    ON a.proposal_id = t.proposal_id

                ORDER BY a.created_at DESC
            """)
        ).mappings().all()

        return {
            "success": True,
            "total_actions": len(result),
            "data": [
                dict(row)
                for row in result
            ]
        }

    except Exception as error:
        db.rollback()
        print(f"History error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve approval history."
        )