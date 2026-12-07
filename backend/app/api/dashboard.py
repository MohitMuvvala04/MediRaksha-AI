from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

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

            procurement_query = db.query(
                func.coalesce(
                    func.sum(
                        ProcurementRecommendation.recommended_order_quantity
                    ),
                    0
                )
            )

            reorder_query = db.query(
                ProcurementRecommendation
            ).filter(
                func.upper(
                    ProcurementRecommendation.procurement_status
                ) == "REORDER_NOW"
            )

            return {
                "success": True,
                "region": "Vijayawada - NTR District",
                "data_source": "PostgreSQL",
                "simulation_mode": True,
                "requested_by": role,

                "procurement": {
                    "total_recommended_order_quantity": float(
                        procurement_query.scalar()
                    ),
                    "medicines_requiring_reorder": reorder_query.count()
                }
            }

        # ==========================================
        # FACILITY / DISTRICT OVERVIEW
        # ==========================================

        facility_query = db.query(Facility)

        if role == "FACILITY_PHARMACIST":
            facility_query = facility_query.filter(
                Facility.id == facility_id
            )

        total_facilities = facility_query.count()

        if role == "FACILITY_PHARMACIST":

            total_medicines = (
                db.query(
                    func.count(
                        func.distinct(InventoryBatch.medicine_id)
                    )
                )
                .filter(
                    InventoryBatch.facility_id == facility_id
                )
                .scalar()
            )

        else:
            total_medicines = db.query(Medicine).count()

        # ==========================================
        # STOCKOUT INTELLIGENCE
        # ==========================================

        stockout_query = db.query(StockoutPrediction)

        if role == "FACILITY_PHARMACIST":
            stockout_query = stockout_query.filter(
                facility_filter(StockoutPrediction)
            )

        critical_stockouts = stockout_query.filter(
            func.upper(StockoutPrediction.risk_level) == "CRITICAL"
        ).count()

        warning_stockouts = stockout_query.filter(
            func.upper(StockoutPrediction.risk_level) == "WARNING"
        ).count()

        safe_stockouts = stockout_query.filter(
            func.upper(StockoutPrediction.risk_level) == "SAFE"
        ).count()

        no_demand = stockout_query.filter(
            func.upper(StockoutPrediction.risk_level) == "NO_DEMAND"
        ).count()

        # ==========================================
        # EXPIRY INTELLIGENCE
        # ==========================================

        expiry_query = db.query(ExpiryIntelligence)

        if role == "FACILITY_PHARMACIST":
            expiry_query = expiry_query.filter(
                facility_filter(ExpiryIntelligence)
            )

        high_expiry_risk = expiry_query.filter(
            func.upper(ExpiryIntelligence.expiry_risk) == "HIGH"
        ).count()

        medium_expiry_risk = expiry_query.filter(
            func.upper(ExpiryIntelligence.expiry_risk) == "MEDIUM"
        ).count()

        low_expiry_risk = expiry_query.filter(
            func.upper(ExpiryIntelligence.expiry_risk) == "LOW"
        ).count()

        predicted_expiry_waste = (
            expiry_query.with_entities(
                func.coalesce(
                    func.sum(
                        ExpiryIntelligence.predicted_expiry_waste
                    ),
                    0
                )
            ).scalar()
        )

        # ==========================================
        # REDISTRIBUTION
        # ==========================================

        transfer_query = db.query(TransferProposal)

        if role == "FACILITY_PHARMACIST":

            transfer_query = transfer_query.filter(
                (
                    (TransferProposal.donor_facility_id == facility_id)
                    |
                    (TransferProposal.recipient_facility_id == facility_id)
                )
            )

        pending_transfers = transfer_query.filter(
            func.upper(TransferProposal.status) == "PENDING_APPROVAL"
        ).count()

        approved_transfers = transfer_query.filter(
            func.upper(TransferProposal.status) == "APPROVED"
        ).count()

        # ==========================================
        # PROCUREMENT
        # ==========================================

        procurement_query = db.query(
            ProcurementRecommendation
        )

        if role == "FACILITY_PHARMACIST":
            procurement_query = procurement_query.filter(
                facility_filter(ProcurementRecommendation)
            )

        total_recommended_procurement = (
            procurement_query.with_entities(
                func.coalesce(
                    func.sum(
                        ProcurementRecommendation.recommended_order_quantity
                    ),
                    0
                )
            ).scalar()
        )

        reorder_now = procurement_query.filter(
            func.upper(
                ProcurementRecommendation.procurement_status
            ) == "REORDER_NOW"
        ).count()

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

        total_inventory_units = inventory_query.scalar()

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
                "total_inventory_units": float(
                    total_inventory_units
                ),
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
                "predicted_expiry_waste_units": float(
                    predicted_expiry_waste
                ),
            },

            "redistribution": {
                "pending_proposals": pending_transfers,
                "approved_proposals": approved_transfers,
            },

            "procurement": {
                "total_recommended_order_quantity": float(
                    total_recommended_procurement
                ),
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