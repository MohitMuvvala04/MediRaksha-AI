from datetime import date, timedelta
import math

from sqlalchemy.orm import Session
from sqlalchemy import func, insert

from app.models.models import (
    Facility,
    Medicine,
    ConsumptionHistory,
    InventoryBatch,
    StockoutPrediction,
    ExpiryIntelligence,
    TransferProposal,
    ProcurementRecommendation,
)

from app.config import (
    CRITICAL_STOCK_DAYS,
    WARNING_STOCK_DAYS,
    DEFAULT_SAFETY_STOCK_DAYS,
    DEFAULT_REVIEW_PERIOD_DAYS,
)


# ============================================================
# 1. DAILY DEMAND CALCULATION (SINGLE PAIR + BULK)
# ============================================================

def calculate_daily_demand(
    db: Session,
    facility_id: str,
    medicine_id: str,
    today: date,
) -> float:

    start_date = today - timedelta(days=27)

    total = (
        db.query(
            func.coalesce(
                func.sum(ConsumptionHistory.consumed_quantity),
                0,
            )
        )
        .filter(
            ConsumptionHistory.facility_id == facility_id,
            ConsumptionHistory.medicine_id == medicine_id,
            ConsumptionHistory.date >= start_date,
            ConsumptionHistory.date <= today,
        )
        .scalar()
    )

    return float(total or 0) / 28


def fetch_bulk_daily_demands(
    db: Session,
    today: date,
) -> dict[tuple[str, str], float]:
    """Fetch 28-day daily demand averages for all facility-medicine pairs in one query."""
    start_date = today - timedelta(days=27)

    rows = (
        db.query(
            ConsumptionHistory.facility_id,
            ConsumptionHistory.medicine_id,
            func.coalesce(
                func.sum(ConsumptionHistory.consumed_quantity),
                0,
            ),
        )
        .filter(
            ConsumptionHistory.date >= start_date,
            ConsumptionHistory.date <= today,
        )
        .group_by(
            ConsumptionHistory.facility_id,
            ConsumptionHistory.medicine_id,
        )
        .all()
    )

    return {
        (facility_id, medicine_id): float(total or 0) / 28
        for facility_id, medicine_id, total in rows
    }


# ============================================================
# 2. STOCKOUT RISK CALCULATION
# ============================================================

def calculate_risk(days_remaining):

    if days_remaining < CRITICAL_STOCK_DAYS:
        return "CRITICAL"

    if days_remaining <= WARNING_STOCK_DAYS:
        return "WARNING"

    return "SAFE"


# ============================================================
# 3. AVAILABLE INVENTORY CALCULATION (SINGLE PAIR + BULK)
# ============================================================

def get_available_stock(
    db: Session,
    facility_id: str,
    medicine_id: str,
    today: date,
) -> float:

    total = (
        db.query(
            func.coalesce(
                func.sum(InventoryBatch.quantity),
                0,
            )
        )
        .filter(
            InventoryBatch.facility_id == facility_id,
            InventoryBatch.medicine_id == medicine_id,
            InventoryBatch.expiry_date >= today,
            InventoryBatch.quantity > 0,
        )
        .scalar()
    )

    return float(total or 0)


def fetch_bulk_available_stocks(
    db: Session,
    today: date,
) -> dict[tuple[str, str], float]:
    """Fetch total available stock for all facility-medicine pairs in one query."""
    rows = (
        db.query(
            InventoryBatch.facility_id,
            InventoryBatch.medicine_id,
            func.coalesce(
                func.sum(InventoryBatch.quantity),
                0,
            ),
        )
        .filter(
            InventoryBatch.expiry_date >= today,
            InventoryBatch.quantity > 0,
        )
        .group_by(
            InventoryBatch.facility_id,
            InventoryBatch.medicine_id,
        )
        .all()
    )

    return {
        (facility_id, medicine_id): float(total or 0)
        for facility_id, medicine_id, total in rows
    }


# ============================================================
# 4. REFRESH STOCKOUT PREDICTIONS
# ============================================================

def refresh_stockout_predictions(
    db: Session,
    today: date,
    *,
    facilities: list | None = None,
    medicines: list | None = None,
    demand_map: dict[tuple[str, str], float] | None = None,
    stock_map: dict[tuple[str, str], float] | None = None,
):

    facilities = facilities if facilities is not None else db.query(Facility).all()
    medicines = medicines if medicines is not None else db.query(Medicine).all()
    demand_map = (
        demand_map if demand_map is not None else fetch_bulk_daily_demands(db, today)
    )
    stock_map = (
        stock_map if stock_map is not None else fetch_bulk_available_stocks(db, today)
    )

    results = []

    for facility in facilities:

        for medicine in medicines:

            pair = (facility.id, medicine.id)
            demand = demand_map.get(pair, 0.0)
            stock = stock_map.get(pair, 0.0)

            if demand > 0:

                days_remaining = stock / demand

                runout_days = math.ceil(days_remaining)

                predicted_date = (
                    today + timedelta(days=runout_days)
                )

                risk = calculate_risk(days_remaining)

            else:

                days_remaining = None
                predicted_date = None
                risk = "NO_DEMAND"

            results.append({
                "facility_id": facility.id,
                "medicine_id": medicine.id,
                "available_stock": round(stock, 2),
                "average_daily_demand": round(demand, 2),
                "days_of_stock": (
                    round(days_remaining, 2)
                    if days_remaining is not None
                    else None
                ),
                "predicted_stockout_date": predicted_date,
                "risk_level": risk,
            })

    # Replace existing predictions using a single batched bulk insert.
    db.query(StockoutPrediction).delete(
        synchronize_session=False
    )

    if results:
        db.execute(
            insert(StockoutPrediction),
            results,
            execution_options={"render_nulls": True},
        )

    return len(results)


# ============================================================
# 5. BATCH-LEVEL EXPIRY SIMULATION
# ============================================================

def simulate_batch_expiry(
    batches,
    daily_demand: float,
    today: date,
):

    batch_records = []

    for batch in batches:

        batch_records.append({
            "batch_id": batch.batch_id,
            "facility_id": batch.facility_id,
            "medicine_id": batch.medicine_id,
            "quantity": float(batch.quantity),
            "remaining": float(batch.quantity),
            "expiry_date": batch.expiry_date,
            "predicted_waste": 0.0,
        })

    if not batch_records:
        return []

    # FEFO: earliest expiry batches are consumed first.
    batch_records.sort(
        key=lambda item: item["expiry_date"]
    )

    if daily_demand <= 0:

        for batch in batch_records:
            batch["predicted_waste"] = batch["remaining"]

        return batch_records

    last_expiry = max(
        batch["expiry_date"]
        for batch in batch_records
    )

    current_day = today

    while current_day <= last_expiry:

        demand_left = daily_demand

        # Consume stock using FEFO.
        for batch in batch_records:

            if demand_left <= 0:
                break

            if (
                batch["expiry_date"] >= current_day
                and batch["remaining"] > 0
            ):

                used = min(
                    batch["remaining"],
                    demand_left,
                )

                batch["remaining"] -= used
                demand_left -= used

        # Mark unused stock as expired.
        for batch in batch_records:

            if batch["expiry_date"] == current_day:

                batch["predicted_waste"] = batch["remaining"]

                batch["remaining"] = 0

        current_day += timedelta(days=1)

    return batch_records


# ============================================================
# 6. EXPIRY RECOMMENDATION
# ============================================================

def get_expiry_recommendation(
    waste,
    expiry_days,
):

    if waste <= 0:
        return "NORMAL_FEFO"

    if expiry_days <= 30:
        return "URGENT_TRANSFER_OR_USE_FIRST"

    if expiry_days <= 90:
        return "TRANSFER_SURPLUS"

    return "MONITOR_AND_USE_FIRST"


# ============================================================
# 7. REFRESH EXPIRY INTELLIGENCE
# ============================================================

def refresh_expiry_intelligence(
    db: Session,
    today: date,
    *,
    demand_map: dict[tuple[str, str], float] | None = None,
):

    demand_map = (
        demand_map if demand_map is not None else fetch_bulk_daily_demands(db, today)
    )

    inventory = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.expiry_date >= today,
            InventoryBatch.quantity > 0,
        )
        .all()
    )

    grouped = {}

    for batch in inventory:

        key = (
            batch.facility_id,
            batch.medicine_id,
        )

        grouped.setdefault(key, []).append(batch)

    results = []

    for (facility_id, medicine_id), batches in grouped.items():

        demand = demand_map.get((facility_id, medicine_id), 0.0)

        simulated = simulate_batch_expiry(
            batches,
            demand,
            today,
        )

        for batch in simulated:

            expiry_days = (
                batch["expiry_date"] - today
            ).days

            waste = batch["predicted_waste"]

            results.append({
                "batch_id": batch["batch_id"],
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "current_quantity": batch["quantity"],
                "daily_demand": round(demand, 2),
                "expiry_date": batch["expiry_date"],
                "days_to_expiry": expiry_days,
                "predicted_expiry_waste": round(waste, 2),
                "expiry_risk": "HIGH" if waste > 0 else "LOW",
                "recommendation": get_expiry_recommendation(
                    waste,
                    expiry_days,
                ),
            })

    # Replace existing expiry intelligence using a single batched bulk insert.
    db.query(ExpiryIntelligence).delete(
        synchronize_session=False
    )

    if results:
        db.execute(
            insert(ExpiryIntelligence),
            results,
            execution_options={"render_nulls": True},
        )

    return len(results)


# ============================================================
# 8. REFRESH PROCUREMENT RECOMMENDATIONS
# ============================================================

def refresh_procurement_recommendations(
    db: Session,
    today: date,
    *,
    facilities: list | None = None,
    medicines: list | None = None,
    demand_map: dict[tuple[str, str], float] | None = None,
    stock_map: dict[tuple[str, str], float] | None = None,
):

    facilities = facilities if facilities is not None else db.query(Facility).all()
    medicines = medicines if medicines is not None else db.query(Medicine).all()
    demand_map = (
        demand_map if demand_map is not None else fetch_bulk_daily_demands(db, today)
    )
    stock_map = (
        stock_map if stock_map is not None else fetch_bulk_available_stocks(db, today)
    )

    approved_transfers = (
        db.query(
            TransferProposal.donor_facility_id,
            TransferProposal.recipient_facility_id,
            TransferProposal.medicine_id,
            TransferProposal.proposed_quantity,
        )
        .filter(
            TransferProposal.status == "APPROVED"
        )
        .all()
    )

    incoming = {}
    outgoing = {}

    for donor_id, recipient_id, medicine_id, proposed_quantity in approved_transfers:

        incoming_key = (
            recipient_id,
            medicine_id,
        )

        outgoing_key = (
            donor_id,
            medicine_id,
        )

        qty = float(proposed_quantity or 0)
        incoming[incoming_key] = incoming.get(incoming_key, 0) + qty
        outgoing[outgoing_key] = outgoing.get(outgoing_key, 0) + qty

    results = []

    for facility in facilities:

        for medicine in medicines:

            pair = (facility.id, medicine.id)
            demand = demand_map.get(pair, 0.0)
            current_stock = stock_map.get(pair, 0.0)

            lead_time = int(
                medicine.lead_time_days or 7
            )

            safety_days = DEFAULT_SAFETY_STOCK_DAYS
            review_days = DEFAULT_REVIEW_PERIOD_DAYS

            incoming_quantity = incoming.get(pair, 0)
            outgoing_quantity = outgoing.get(pair, 0)

            # Approved transfers already update actual inventory
            # batches in PostgreSQL. Do not count them twice.
            inventory_position = max(
                0,
                current_stock,
            )

            if demand <= 0:

                reorder_point = 0
                target_stock = 0
                order_quantity = 0
                status = "NO_DEMAND"

            else:

                reorder_point = demand * (
                    lead_time + safety_days
                )

                target_stock = demand * (
                    lead_time
                    + safety_days
                    + review_days
                )

                if inventory_position <= reorder_point:

                    order_quantity = math.ceil(
                        max(
                            0,
                            target_stock - inventory_position,
                        )
                    )

                    status = "REORDER_NOW"

                elif inventory_position < target_stock:

                    order_quantity = 0
                    status = "MONITOR"

                else:

                    order_quantity = 0
                    status = "STOCK_SUFFICIENT"

            results.append({
                "facility_id": facility.id,
                "facility_name": facility.name,
                "medicine_id": medicine.id,
                "medicine_name": medicine.name,
                "current_stock": round(current_stock, 2),
                "average_daily_demand": round(demand, 2),
                "lead_time_days": lead_time,
                "safety_stock_days": safety_days,
                "review_period_days": review_days,
                "reorder_point": round(reorder_point, 2),
                "target_stock": round(target_stock, 2),
                "approved_incoming_transfers": round(
                    incoming_quantity, 2
                ),
                "approved_outgoing_transfers": round(
                    outgoing_quantity, 2
                ),
                "inventory_position": round(
                    inventory_position, 2
                ),
                "recommended_order_quantity": order_quantity,
                "procurement_status": status,
            })

    # Replace existing procurement recommendations using a single batched bulk insert.
    db.query(ProcurementRecommendation).delete(
        synchronize_session=False
    )

    if results:
        db.execute(
            insert(ProcurementRecommendation),
            results,
            execution_options={"render_nulls": True},
        )

    return len(results)


# ============================================================
# 9. MASTER INVENTORY INTELLIGENCE REFRESH
# ============================================================

def refresh_inventory_intelligence(
    db: Session,
):

    today = date.today()

    facilities = db.query(Facility).all()
    medicines = db.query(Medicine).all()
    demand_map = fetch_bulk_daily_demands(db, today)
    stock_map = fetch_bulk_available_stocks(db, today)

    stockout_count = refresh_stockout_predictions(
        db,
        today,
        facilities=facilities,
        medicines=medicines,
        demand_map=demand_map,
        stock_map=stock_map,
    )

    expiry_count = refresh_expiry_intelligence(
        db,
        today,
        demand_map=demand_map,
    )

    procurement_count = refresh_procurement_recommendations(
        db,
        today,
        facilities=facilities,
        medicines=medicines,
        demand_map=demand_map,
        stock_map=stock_map,
    )

    # IMPORTANT:
    # No db.commit() or db.rollback() here.
    # The calling API controls the complete transaction.

    return {
        "success": True,
        "message": "Inventory intelligence refreshed successfully.",
        "updated": {
            "stockout_predictions": stockout_count,
            "expiry_intelligence": expiry_count,
            "procurement_recommendations": procurement_count,
        },
    }
