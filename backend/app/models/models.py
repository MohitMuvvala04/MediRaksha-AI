
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Date,
    DateTime,
    Text,
    ForeignKey,
    Index,
)
from sqlalchemy.sql import func

from app.database import Base


# ============================================================
# 1. FACILITIES
# ============================================================

class Facility(Base):
    __tablename__ = "facilities"

    id = Column(String(20), primary_key=True)
    name = Column(String(150), nullable=False)
    type = Column(String(50))
    area = Column(String(100))
    latitude = Column(Float)
    longitude = Column(Float)
    is_warehouse = Column(Boolean, default=False)


# ============================================================
# 2. MEDICINES
# ============================================================

class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(String(20), primary_key=True)
    name = Column(String(150), nullable=False)
    category = Column(String(100))
    unit = Column(String(50))
    lead_time_days = Column(Integer, default=7)


# ============================================================
# 3. CONSUMPTION HISTORY
# ============================================================

class ConsumptionHistory(Base):
    __tablename__ = "consumption_history"
    __table_args__ = (
        Index(
            "ix_consumption_history_fac_med_date",
            "facility_id",
            "medicine_id",
            "date",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    date = Column(Date, nullable=False, index=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    consumed_quantity = Column(Float, nullable=False)


# ============================================================
# 4. INVENTORY BATCHES
# ============================================================

class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        Index(
            "ix_inventory_batches_fac_med_exp",
            "facility_id",
            "medicine_id",
            "expiry_date",
        ),
    )

    batch_id = Column(String(100), primary_key=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    quantity = Column(Float, nullable=False)
    expiry_date = Column(Date, nullable=False, index=True)
    received_date = Column(Date)


# ============================================================
# 5. STOCKOUT PREDICTIONS
# ============================================================

class StockoutPrediction(Base):
    __tablename__ = "stockout_predictions"
    __table_args__ = (
        Index(
            "ix_stockout_predictions_fac_med",
            "facility_id",
            "medicine_id",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    available_stock = Column(Float)
    average_daily_demand = Column(Float)
    days_of_stock = Column(Float)
    predicted_stockout_date = Column(Date)
    risk_level = Column(String(30), index=True)


# ============================================================
# 6. EXPIRY INTELLIGENCE
# ============================================================

class ExpiryIntelligence(Base):
    __tablename__ = "expiry_intelligence"
    __table_args__ = (
        Index(
            "ix_expiry_intelligence_fac_risk",
            "facility_id",
            "expiry_risk",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    batch_id = Column(
        String(100),
        ForeignKey("inventory_batches.batch_id"),
        index=True,
    )

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    current_quantity = Column(Float)
    daily_demand = Column(Float)
    expiry_date = Column(Date)
    days_to_expiry = Column(Integer, index=True)
    predicted_expiry_waste = Column(Float)
    expiry_risk = Column(String(30), index=True)
    recommendation = Column(String(100))


# ============================================================
# 7. TRANSFER PROPOSALS
# ============================================================

class TransferProposal(Base):
    __tablename__ = "transfer_proposals"
    __table_args__ = (
        Index(
            "ix_transfer_proposals_status_date",
            "status",
            "generated_date",
        ),
    )

    proposal_id = Column(String(100), primary_key=True)

    donor_facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    donor_facility_name = Column(String(150))

    recipient_facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    recipient_facility_name = Column(String(150))

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    medicine_name = Column(String(150))

    batch_id = Column(
        String(100),
        ForeignKey("inventory_batches.batch_id")
    )

    proposed_quantity = Column(Float)

    donor_stock_before_transfer = Column(Float)
    donor_remaining_stock = Column(Float)

    recipient_stock_before_transfer = Column(Float)
    recipient_stock_after_transfer = Column(Float)

    recipient_days_of_stock = Column(Float)
    recipient_days_after_transfer = Column(Float)

    distance_km = Column(Float)
    travel_time_hours = Column(Float)

    arrival_date = Column(Date)
    expiry_date = Column(Date)
    days_to_expiry = Column(Integer)
    shelf_life_on_arrival_days = Column(Integer)

    expiry_feasible_quantity = Column(Float)
    estimated_consumption_before_expiry = Column(Float)

    expiry_feasibility = Column(String(30))
    reason = Column(Text)

    generated_date = Column(Date, index=True)

    status = Column(
        String(30),
        default="PENDING_APPROVAL",
        index=True,
    )


# ============================================================
# 8. PROCUREMENT RECOMMENDATIONS
# ============================================================

class ProcurementRecommendation(Base):
    __tablename__ = "procurement_recommendations"
    __table_args__ = (
        Index(
            "ix_procurement_fac_med",
            "facility_id",
            "medicine_id",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    facility_name = Column(String(150))

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    medicine_name = Column(String(150))

    current_stock = Column(Float)
    average_daily_demand = Column(Float)

    lead_time_days = Column(Integer)
    safety_stock_days = Column(Integer)
    review_period_days = Column(Integer)

    reorder_point = Column(Float)
    target_stock = Column(Float)

    approved_incoming_transfers = Column(Float)
    approved_outgoing_transfers = Column(Float)

    inventory_position = Column(Float)
    recommended_order_quantity = Column(Float)

    procurement_status = Column(String(30), index=True)


# ============================================================
# 9. DEMAND FORECASTS
# ============================================================

class DemandForecast(Base):
    __tablename__ = "demand_forecasts"
    __table_args__ = (
        Index(
            "ix_demand_forecasts_fac_med_date",
            "facility_id",
            "medicine_id",
            "forecast_date",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        index=True,
    )

    forecast_date = Column(Date, index=True)
    predicted_demand = Column(Float)
    model_used = Column(String(50), index=True)

    forecast_horizon_day = Column(Integer)
    data_type = Column(String(50))


# ============================================================
# 10. NOTIFICATIONS
# ============================================================

class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_fac_read_created",
            "facility_id",
            "is_read",
            "created_at",
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        nullable=True,
        index=True,
    )

    medicine_id = Column(
        String(20),
        ForeignKey("medicines.id"),
        nullable=True
    )

    title = Column(String(200), nullable=False)
    message = Column(Text)

    severity = Column(String(30), index=True)
    channel = Column(String(30), default="IN_APP")

    is_read = Column(Boolean, default=False, index=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )


# ============================================================
# 11. APPROVAL HISTORY
# ============================================================

class ApprovalHistory(Base):
    __tablename__ = "approval_history"

    id = Column(Integer, primary_key=True, autoincrement=True)

    proposal_id = Column(
        String(100),
        ForeignKey("transfer_proposals.proposal_id"),
        index=True,
    )

    action = Column(String(30), nullable=False)
    approved_by = Column(String(150))
    comments = Column(Text)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )


# ============================================================
# 12. USERS - AUTHENTICATION AND ROLE-BASED ACCESS
# ============================================================

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)

    email = Column(
        String(255),
        nullable=False,
        unique=True,
        index=True
    )

    full_name = Column(String(150), nullable=False)

    password_hash = Column(String(255), nullable=False)

    # Supported roles:
    # DISTRICT_ADMIN
    # DISTRICT_PHARMACIST
    # FACILITY_PHARMACIST
    # PROCUREMENT_OFFICER

    role = Column(String(40), nullable=False)

    # Facility pharmacists must be assigned a facility.
    # District-level users can have NULL.

    facility_id = Column(
        String(20),
        ForeignKey("facilities.id"),
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )


# ============================================================
# 13. PASSWORD RESET TOKENS
# ============================================================

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    # SHA-256 hash of the original reset token.
    # The original token is never stored in the database.

    token_hash = Column(
        String(64),
        primary_key=True
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    used_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
