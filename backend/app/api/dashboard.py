from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import (
    User,
    Facility,
    Medicine,
    InventoryBatch,
    StockoutPrediction,
    ExpiryIntelligence,
    TransferProposal,
    ProcurementRecommendation,
)
from app.services.security import require_roles


router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"]
)


DASHBOARD_ROLES = (
    "DISTRICT_ADMIN",
    "DISTRICT_PHARMACIST",
    "FACILITY_PHARMACIST",
    "PROCUREMENT_OFFICER"
)


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*DASHBOARD_ROLES)
    )
):

    try:

        role = current_user.role
        facility_id = current_user.facility_id

        # ==========================================
        # FACILITY ACCESS CONTROL
        # ==========================================

        if role == "FACILITY_PHARMACIST":

            if not facility_id:
                raise HTTPException(
                    status_code=403,
                    detail="Your account is not assigned to a facility."
                )

            facility_filter = lambda model: model.facility_id == facility_id

        else:

            facility_filter = lambda model: True

        # ==========================================
        # PROCUREMENT OFFICER DASHBOARD
        # ==========================================

        if role == "PROCUREMENT_OFFICER":

            proc_row = db.query(
                func.coalesce(
                    func.sum(
                        ProcurementRecommendation.recommended_order_quantity
                    ),
                    0
                ).label("total_qty"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                func.upper(
                                    ProcurementRecommendation.procurement_status
                                ) == "REORDER_NOW",
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0
                ).label("reorder_count"),
            ).one()

            return {
                "success": True,
                "region": "Vijayawada - NTR District",
                "data_source": "PostgreSQL",
                "simulation_mode": True,
                "requested_by": role,

                "procurement": {
                    "total_recommended_order_quantity": float(
                        proc_row.total_qty or 0
                    ),
                    "medicines_requiring_reorder": int(
                        proc_row.reorder_count or 0
                    )
                }
            }

        # ==========================================
        # FACILITY / DISTRICT OVERVIEW
        # ==========================================

        facility_query = db.query(func.count(Facility.id))

        if role == "FACILITY_PHARMACIST":
            facility_query = facility_query.filter(
                Facility.id == facility_id
            )

        total_facilities = int(facility_query.scalar() or 0)

        if role == "FACILITY_PHARMACIST":

            total_medicines = int(
                db.query(
                    func.count(
                        func.distinct(InventoryBatch.medicine_id)
                    )
                )
                .filter(
                    InventoryBatch.facility_id == facility_id
                )
                .scalar() or 0
            )

        else:
            total_medicines = int(db.query(func.count(Medicine.id)).scalar() or 0)

        # ==========================================
        # STOCKOUT INTELLIGENCE (SINGLE AGGREGATE)
        # ==========================================

        stockout_risk_upper = func.upper(StockoutPrediction.risk_level)
        stockout_query = db.query(
            func.coalesce(
                func.sum(case((stockout_risk_upper == "CRITICAL", 1), else_=0)),
                0,
            ).label("critical"),
            func.coalesce(
                func.sum(case((stockout_risk_upper == "WARNING", 1), else_=0)),
                0,
            ).label("warning"),
            func.coalesce(
                func.sum(case((stockout_risk_upper == "SAFE", 1), else_=0)),
                0,
            ).label("safe"),
            func.coalesce(
                func.sum(case((stockout_risk_upper == "NO_DEMAND", 1), else_=0)),
                0,
            ).label("no_demand"),
        )

        if role == "FACILITY_PHARMACIST":
            stockout_query = stockout_query.filter(
                facility_filter(StockoutPrediction)
            )

        stockout_row = stockout_query.one()
        critical_stockouts = int(stockout_row.critical or 0)
        warning_stockouts = int(stockout_row.warning or 0)
        safe_stockouts = int(stockout_row.safe or 0)
        no_demand = int(stockout_row.no_demand or 0)

        # ==========================================
        # EXPIRY INTELLIGENCE (SINGLE AGGREGATE)
        # ==========================================

        expiry_risk_upper = func.upper(ExpiryIntelligence.expiry_risk)
        expiry_query = db.query(
            func.coalesce(
                func.sum(case((expiry_risk_upper == "HIGH", 1), else_=0)),
                0,
            ).label("high"),
            func.coalesce(
                func.sum(case((expiry_risk_upper == "MEDIUM", 1), else_=0)),
                0,
            ).label("medium"),
            func.coalesce(
                func.sum(case((expiry_risk_upper == "LOW", 1), else_=0)),
                0,
            ).label("low"),
            func.coalesce(
                func.sum(ExpiryIntelligence.predicted_expiry_waste),
                0,
            ).label("waste"),
        )

        if role == "FACILITY_PHARMACIST":
            expiry_query = expiry_query.filter(
                facility_filter(ExpiryIntelligence)
            )

        expiry_row = expiry_query.one()
        high_expiry_risk = int(expiry_row.high or 0)
        medium_expiry_risk = int(expiry_row.medium or 0)
        low_expiry_risk = int(expiry_row.low or 0)
        predicted_expiry_waste = float(expiry_row.waste or 0)

        # ==========================================
        # REDISTRIBUTION (SINGLE AGGREGATE)
        # ==========================================

        transfer_status_upper = func.upper(TransferProposal.status)
        transfer_query = db.query(
            func.coalesce(
                func.sum(case((transfer_status_upper == "PENDING_APPROVAL", 1), else_=0)),
                0,
            ).label("pending"),
            func.coalesce(
                func.sum(case((transfer_status_upper == "APPROVED", 1), else_=0)),
                0,
            ).label("approved"),
        )

        if role == "FACILITY_PHARMACIST":

            transfer_query = transfer_query.filter(
                (
                    (TransferProposal.donor_facility_id == facility_id)
                    |
                    (TransferProposal.recipient_facility_id == facility_id)
                )
            )

        transfer_row = transfer_query.one()
        pending_transfers = int(transfer_row.pending or 0)
        approved_transfers = int(transfer_row.approved or 0)

        # ==========================================
        # PROCUREMENT (SINGLE AGGREGATE)
        # ==========================================

        procurement_query = db.query(
            func.coalesce(
                func.sum(
                    ProcurementRecommendation.recommended_order_quantity
                ),
                0
            ).label("total_qty"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            func.upper(
                                ProcurementRecommendation.procurement_status
                            ) == "REORDER_NOW",
                            1,
                        ),
                        else_=0,
                    )
                ),
                0
            ).label("reorder_now"),
        )

        if role == "FACILITY_PHARMACIST":
            procurement_query = procurement_query.filter(
                facility_filter(ProcurementRecommendation)
            )

        procurement_row = procurement_query.one()
        total_recommended_procurement = float(procurement_row.total_qty or 0)
        reorder_now = int(procurement_row.reorder_now or 0)

        # ==========================================
        # TOTAL INVENTORY
        # ==========================================

        inventory_query = db.query(
            func.coalesce(
                func.sum(InventoryBatch.quantity),
                0
            )
        )

        if role == "FACILITY_PHARMACIST":
            inventory_query = inventory_query.filter(
                InventoryBatch.facility_id == facility_id
            )

        total_inventory_units = float(inventory_query.scalar() or 0)

        # ==========================================
        # FINAL DASHBOARD RESPONSE
        # ==========================================

        return {

            "success": True,

            "region": "Vijayawada - NTR District",

            "data_source": "PostgreSQL",

            "simulation_mode": True,

            "requested_by": role,

            "overview": {
                "total_facilities": total_facilities,
                "total_medicines": total_medicines,
                "total_inventory_units": total_inventory_units,
            },

            "stockout_intelligence": {
                "critical": critical_stockouts,
                "warning": warning_stockouts,
                "safe": safe_stockouts,
                "no_demand": no_demand,
                "total_records": (
                    critical_stockouts
                    + warning_stockouts
                    + safe_stockouts
                    + no_demand
                ),
            },

            "expiry_intelligence": {
                "high_risk_batches": high_expiry_risk,
                "medium_risk_batches": medium_expiry_risk,
                "low_risk_batches": low_expiry_risk,
                "predicted_expiry_waste_units": predicted_expiry_waste,
            },

            "redistribution": {
                "pending_proposals": pending_transfers,
                "approved_proposals": approved_transfers,
            },

            "procurement": {
                "total_recommended_order_quantity": total_recommended_procurement,
                "medicines_requiring_reorder": reorder_now,
            },
        }

    except HTTPException:
        raise

    except Exception as error:

        print(f"Dashboard error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate dashboard summary."
        )
