import math
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import auth as auth_api
from app.config import WAREHOUSE_RESERVE_PERCENTAGE
from app.database import Base, get_db
from app.engine.expiry import get_recommendation, simulate_batch_expiry
from app.engine.forecasting import (
    create_features,
    holt_winters_forecast,
    moving_average_forecast,
)
from app.engine.redistribution import (
    calculate_expiry_feasible_quantity,
    calculate_road_distance,
    calculate_travel_time,
    generate_transfer_proposals,
    haversine_distance,
)
from app.engine.stockout import calculate_risk
from app.main import app
from app.models.models import (
    ApprovalHistory,
    ConsumptionHistory,
    ExpiryIntelligence,
    Facility,
    InventoryBatch,
    Medicine,
    Notification,
    ProcurementRecommendation,
    StockoutPrediction,
    TransferProposal,
    User,
)
from app.services.inventory_refresh import (
    refresh_expiry_intelligence,
    refresh_inventory_intelligence,
    refresh_procurement_recommendations,
    refresh_stockout_predictions,
)
from app.services.security import create_access_token, hash_password


class TestEngineCalculationsPhase4(unittest.TestCase):
    def test_stockout_calculate_risk_thresholds(self):
        self.assertEqual(calculate_risk(0), "CRITICAL")
        self.assertEqual(calculate_risk(6.9), "CRITICAL")
        self.assertEqual(calculate_risk(7.0), "WARNING")
        self.assertEqual(calculate_risk(14.0), "WARNING")
        self.assertEqual(calculate_risk(14.1), "SAFE")

    def test_expiry_fefo_simulation_and_recommendations(self):
        today = date.today()
        group = pd.DataFrame(
            [
                {
                    "batch_id": "B-LATER",
                    "quantity": 50,
                    "expiry_date": pd.Timestamp(today + timedelta(days=20)),
                },
                {
                    "batch_id": "B-SOONER",
                    "quantity": 40,
                    "expiry_date": pd.Timestamp(today + timedelta(days=3)),
                },
            ]
        )

        # Daily demand = 5 over 4 days (today..today+3 inclusive = 4 days => 20 consumed from B-SOONER first)
        # B-SOONER expires on today+3 with 40 - 20 = 20 wasted; B-LATER finishes remaining 50 within 10 more days (before +20).
        result = simulate_batch_expiry(group, daily_demand=5.0)
        by_id = {row["batch_id"]: row for row in result}
        self.assertEqual(by_id["B-SOONER"]["predicted_waste"], 20)
        self.assertEqual(by_id["B-LATER"]["predicted_waste"], 0)

        # Zero demand => 100% of every batch becomes predicted waste
        zero_result = simulate_batch_expiry(group, daily_demand=0.0)
        zero_by_id = {row["batch_id"]: row for row in zero_result}
        self.assertEqual(zero_by_id["B-SOONER"]["predicted_waste"], 40)
        self.assertEqual(zero_by_id["B-LATER"]["predicted_waste"], 50)

        # Recommendation buckets
        self.assertEqual(get_recommendation(0, 10), "NORMAL_FEFO")
        self.assertEqual(get_recommendation(10, 30), "URGENT_TRANSFER_OR_USE_FIRST")
        self.assertEqual(get_recommendation(10, 31), "TRANSFER_SURPLUS")
        self.assertEqual(get_recommendation(10, 90), "TRANSFER_SURPLUS")
        self.assertEqual(get_recommendation(10, 91), "MONITOR_AND_USE_FIRST")

    def test_redistribution_distance_time_expiry_and_30_percent_reserve(self):
        # Distance & travel helpers
        straight_km = haversine_distance(16.5062, 80.6480, 16.5162, 80.6580)
        road_km = calculate_road_distance(16.5062, 80.6480, 16.5162, 80.6580)
        self.assertGreater(straight_km, 1.0)
        self.assertLess(straight_km, 2.5)
        self.assertAlmostEqual(road_km, straight_km * 1.35, places=4)
        self.assertAlmostEqual(calculate_travel_time(40.0), 1.5, places=4)

        # Expiry feasible quantity subtracts recipient stock remaining upon arrival
        today = date.today()
        arrival = today + timedelta(days=1)
        # days_available = 10, stock_at_arrival = max(0, 20 - 10*1) = 10, usable_capacity = 10*10 - 10 = 90
        self.assertEqual(
            calculate_expiry_feasible_quantity(
                recipient_stock=20,
                daily_demand=10,
                arrival_date=arrival,
                batch_expiry=arrival + timedelta(days=10),
            ),
            90,
        )
        self.assertEqual(
            calculate_expiry_feasible_quantity(
                recipient_stock=20,
                daily_demand=0,
                arrival_date=arrival,
                batch_expiry=arrival + timedelta(days=10),
            ),
            0,
        )

        # Full proposal generation enforcing 30% warehouse reserve & FEFO batch order
        mock_data = {
            "facilities": pd.DataFrame(
                [
                    {
                        "id": "FAC000",
                        "name": "Central Warehouse",
                        "latitude": 16.5062,
                        "longitude": 80.6480,
                        "is_warehouse": True,
                    },
                    {
                        "id": "FAC001",
                        "name": "Critical Clinic",
                        "latitude": 16.5100,
                        "longitude": 80.6500,
                        "is_warehouse": False,
                    },
                ]
            ),
            "medicines": pd.DataFrame(
                [
                    {"id": "MED001", "name": "Paracetamol 500mg", "lead_time_days": 5},
                ]
            ),
            "inventory": pd.DataFrame(
                [
                    {
                        "batch_id": "B-WH-EARLY",
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "quantity": 100,
                        "expiry_date": (today + timedelta(days=30)).isoformat(),
                    },
                    {
                        "batch_id": "B-WH-LATE",
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "quantity": 50,
                        "expiry_date": (today + timedelta(days=120)).isoformat(),
                    },
                ]
            ),
            "stockout": pd.DataFrame(
                [
                    {
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "available_stock": 150,
                        "average_daily_demand": 0.0,
                        "days_of_stock": 999.0,
                        "risk_level": "NO_DEMAND",
                    },
                    {
                        "facility_id": "FAC001",
                        "medicine_id": "MED001",
                        "available_stock": 10,
                        "average_daily_demand": 5.0,
                        "days_of_stock": 2.0,
                        "risk_level": "CRITICAL",
                    },
                ]
            ),
            "expiry": pd.DataFrame(
                [
                    {
                        "batch_id": "B-WH-EARLY",
                        "expiry_date": (today + timedelta(days=30)).isoformat(),
                        "predicted_expiry_waste": 10,
                    }
                ]
            ),
        }

        with (
            patch("app.engine.redistribution.load_data", return_value=mock_data),
            patch("pandas.DataFrame.to_csv"),
        ):
            proposals = generate_transfer_proposals()

        self.assertFalse(proposals.empty)
        total_proposed = int(proposals["proposed_quantity"].sum())
        # Target = 14 days * 5/day = 70 minus existing 10 = 60 needed; donor reserve = ceil(150 * 0.30) = 45 -> max transferable = 105
        min_reserve = math.ceil(150 * WAREHOUSE_RESERVE_PERCENTAGE / 100)
        self.assertLessEqual(total_proposed, 150 - min_reserve)
        self.assertEqual(total_proposed, 60)
        # Earliest-expiring batch must be selected first under FEFO
        self.assertEqual(proposals.iloc[0]["batch_id"], "B-WH-EARLY")

    def test_redistribution_multi_batch_and_multi_recipient_reserve_enforced(self):
        today = date.today()
        # Warehouse has 100 total across 2 batches (50 early + 50 late) -> reserve=30, max transferable=70.
        # Recipient 1 needs 60 (must span B-WH-EARLY:50 + B-WH-LATE:10).
        # Recipient 2 needs 50 (only 10 remaining headroom before 30% reserve is reached).
        mock_data = {
            "facilities": pd.DataFrame(
                [
                    {
                        "id": "FAC000",
                        "name": "Central Warehouse",
                        "latitude": 16.5062,
                        "longitude": 80.6480,
                        "is_warehouse": True,
                    },
                    {
                        "id": "FAC001",
                        "name": "Priority Clinic",
                        "latitude": 16.5100,
                        "longitude": 80.6500,
                        "is_warehouse": False,
                    },
                    {
                        "id": "FAC002",
                        "name": "Secondary Clinic",
                        "latitude": 16.5120,
                        "longitude": 80.6520,
                        "is_warehouse": False,
                    },
                ]
            ),
            "medicines": pd.DataFrame(
                [{"id": "MED001", "name": "Paracetamol 500mg", "lead_time_days": 5}]
            ),
            "inventory": pd.DataFrame(
                [
                    {
                        "batch_id": "B-WH-EARLY",
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "quantity": 50,
                        "expiry_date": (today + timedelta(days=30)).isoformat(),
                    },
                    {
                        "batch_id": "B-WH-LATE",
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "quantity": 50,
                        "expiry_date": (today + timedelta(days=120)).isoformat(),
                    },
                ]
            ),
            "stockout": pd.DataFrame(
                [
                    {
                        "facility_id": "FAC000",
                        "medicine_id": "MED001",
                        "available_stock": 100,
                        "average_daily_demand": 0.0,
                        "days_of_stock": 999.0,
                        "risk_level": "NO_DEMAND",
                    },
                    {
                        "facility_id": "FAC001",
                        "medicine_id": "MED001",
                        "available_stock": 10,
                        "average_daily_demand": 5.0,
                        "days_of_stock": 2.0,
                        "risk_level": "CRITICAL",
                    },
                    {
                        "facility_id": "FAC002",
                        "medicine_id": "MED001",
                        "available_stock": 20,
                        "average_daily_demand": 5.0,
                        "days_of_stock": 4.0,
                        "risk_level": "CRITICAL",
                    },
                ]
            ),
            "expiry": pd.DataFrame(
                [
                    {
                        "batch_id": "B-WH-EARLY",
                        "expiry_date": (today + timedelta(days=30)).isoformat(),
                        "predicted_expiry_waste": 10,
                    }
                ]
            ),
        }

        with (
            patch("app.engine.redistribution.load_data", return_value=mock_data),
            patch("pandas.DataFrame.to_csv"),
        ):
            proposals = generate_transfer_proposals()

        self.assertEqual(len(proposals), 3)
        total_transferred = int(proposals["proposed_quantity"].sum())
        min_reserve = math.ceil(100 * WAREHOUSE_RESERVE_PERCENTAGE / 100)
        self.assertEqual(min_reserve, 30)
        self.assertEqual(total_transferred, 70)
        self.assertLessEqual(total_transferred, 100 - min_reserve)

        # Verify FAC001 got 50 from B-WH-EARLY then 10 from B-WH-LATE, and FAC002 got only 10
        fac1 = proposals[proposals["recipient_facility_id"] == "FAC001"]
        self.assertEqual(list(fac1["batch_id"]), ["B-WH-EARLY", "B-WH-LATE"])
        self.assertEqual([int(x) for x in fac1["proposed_quantity"]], [50, 10])
        self.assertEqual(int(fac1.iloc[0]["donor_stock_before_transfer"]), 100)
        self.assertEqual(int(fac1.iloc[0]["donor_remaining_stock"]), 50)
        self.assertEqual(int(fac1.iloc[1]["donor_stock_before_transfer"]), 50)
        self.assertEqual(int(fac1.iloc[1]["donor_remaining_stock"]), 40)

        fac2 = proposals[proposals["recipient_facility_id"] == "FAC002"]
        self.assertEqual([int(x) for x in fac2["proposed_quantity"]], [10])
        self.assertEqual(int(fac2.iloc[0]["donor_stock_before_transfer"]), 40)
        self.assertEqual(int(fac2.iloc[0]["donor_remaining_stock"]), 30)

    def test_forecasting_models_and_features(self):
        history = [10.0 + (i % 7) for i in range(45)]
        ma = moving_average_forecast(history, horizon=14)
        self.assertEqual(len(ma), 14)
        self.assertTrue(all(x >= 0 for x in ma))
        expected_ma = float(sum(history[-28:]) / 28)
        self.assertAlmostEqual(float(ma[0]), expected_ma, places=6)

        hw = holt_winters_forecast(history, horizon=14)
        self.assertEqual(len(hw), 14)
        self.assertTrue(all(x >= 0 for x in hw))

        self.assertIsNone(create_features(history[:10], date.today()))
        feat = create_features(history, date.today())
        for col in ("day_of_week", "lag_1", "lag_7", "lag_14", "rolling_mean_7", "rolling_mean_14"):
            self.assertIn(col, feat)


class TestDatabaseRefreshAndApprovalsPhase4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=cls.engine,
        )
        Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        auth_api.clear_login_rate_limit()
        db = self.SessionLocal()
        for model in (
            Notification,
            ApprovalHistory,
            TransferProposal,
            ProcurementRecommendation,
            ExpiryIntelligence,
            StockoutPrediction,
            ConsumptionHistory,
            InventoryBatch,
            User,
            Medicine,
            Facility,
        ):
            db.query(model).delete()

        today = date.today()
        db.add_all(
            [
                Facility(id="FAC000", name="Central Warehouse", type="District Warehouse", is_warehouse=True),
                Facility(id="FAC001", name="District Hospital", type="Hospital", is_warehouse=False),
                Facility(id="FAC002", name="UHC North", type="Urban Health Centre", is_warehouse=False),
            ]
        )
        db.add(Medicine(id="MED001", name="Paracetamol 500mg", category="Analgesic", unit="Tablet", lead_time_days=5))
        db.add_all(
            [
                InventoryBatch(
                    batch_id="B-WH-100",
                    facility_id="FAC000",
                    medicine_id="MED001",
                    quantity=100,
                    expiry_date=today + timedelta(days=60),
                    received_date=today - timedelta(days=10),
                ),
                InventoryBatch(
                    batch_id="B-WH-EXP",
                    facility_id="FAC000",
                    medicine_id="MED001",
                    quantity=500,
                    expiry_date=today - timedelta(days=1),
                    received_date=today - timedelta(days=40),
                ),
                InventoryBatch(
                    batch_id="B-FAC001-LOW",
                    facility_id="FAC001",
                    medicine_id="MED001",
                    quantity=20,
                    expiry_date=today + timedelta(days=40),
                    received_date=today - timedelta(days=5),
                ),
            ]
        )

        # Seed consumption history for FAC001: 280 units over last 28 days => 10.0 units/day
        for offset in range(14):
            db.add(
                ConsumptionHistory(
                    date=today - timedelta(days=offset),
                    facility_id="FAC001",
                    medicine_id="MED001",
                    consumed_quantity=20.0,
                )
            )

        db.add_all(
            [
                TransferProposal(
                    proposal_id="PROP-OK",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-WH-100",
                    proposed_quantity=40,
                    expiry_date=today + timedelta(days=60),
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
                TransferProposal(
                    proposal_id="PROP-RESERVE-FAIL",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-WH-100",
                    proposed_quantity=80,
                    expiry_date=today + timedelta(days=60),
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
                TransferProposal(
                    proposal_id="PROP-EXPIRED",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-WH-EXP",
                    proposed_quantity=20,
                    expiry_date=today - timedelta(days=1),
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
                TransferProposal(
                    proposal_id="PROP-SAME-FAC",
                    donor_facility_id="FAC001",
                    donor_facility_name="District Hospital",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-FAC001-LOW",
                    proposed_quantity=5,
                    expiry_date=today + timedelta(days=40),
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
                TransferProposal(
                    proposal_id="PROP-BAD-QTY",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-WH-100",
                    proposed_quantity=0,
                    expiry_date=today + timedelta(days=60),
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
            ]
        )

        db.add(
            User(
                id="u-dpharm",
                email="dpharm@mediraksha.local",
                full_name="District Pharmacist",
                password_hash=hash_password("StrongPass#1234"),
                role="DISTRICT_PHARMACIST",
                facility_id=None,
                is_active=True,
            )
        )
        db.commit()
        db.close()

        def override_get_db():
            session = self.SessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token('u-dpharm')}"}

    # --------------------------------------------------------
    # 1. INVENTORY REFRESH & PROCUREMENT CALCULATION REGRESSION
    # --------------------------------------------------------

    def test_inventory_refresh_excludes_expired_and_computes_procurement(self):
        db = self.SessionLocal()
        try:
            # Add an approved incoming transfer to FAC001 to verify inventory_position adjustment
            db.add(
                TransferProposal(
                    proposal_id="PROP-APPROVED-IN",
                    donor_facility_id="FAC000",
                    recipient_facility_id="FAC001",
                    medicine_id="MED001",
                    batch_id="B-WH-100",
                    proposed_quantity=50,
                    status="APPROVED",
                )
            )
            db.commit()

            summary = refresh_inventory_intelligence(db)
            db.commit()

            self.assertTrue(summary["success"])
            # FAC000 (100 non-expired stock, 0 demand -> NO_DEMAND), FAC001 (20 stock, 10/day -> CRITICAL), FAC002 (0, 0 -> NO_DEMAND)
            wh_sp = (
                db.query(StockoutPrediction)
                .filter_by(facility_id="FAC000", medicine_id="MED001")
                .one()
            )
            self.assertEqual(wh_sp.available_stock, 100)  # B-WH-EXP (500) excluded!
            self.assertEqual(wh_sp.risk_level, "NO_DEMAND")

            fac1_sp = (
                db.query(StockoutPrediction)
                .filter_by(facility_id="FAC001", medicine_id="MED001")
                .one()
            )
            self.assertEqual(fac1_sp.available_stock, 20)
            self.assertEqual(fac1_sp.average_daily_demand, 10.0)
            self.assertEqual(fac1_sp.days_of_stock, 2.0)
            self.assertEqual(fac1_sp.risk_level, "CRITICAL")

            fac1_proc = (
                db.query(ProcurementRecommendation)
                .filter_by(facility_id="FAC001", medicine_id="MED001")
                .one()
            )
            # Approved transfers already update inventory_batches; inventory_position tracks current_stock (20) without double counting.
            # approved_incoming_transfers is still recorded (50) for audit visibility.
            # lead_time=5 + safety=7 => reorder_point = 10*12 = 120; target = 10*(5+7+14) = 260
            # inventory_position = 20 <= 120 => REORDER_NOW (260 - 20 = 240)
            self.assertEqual(fac1_proc.reorder_point, 120.0)
            self.assertEqual(fac1_proc.target_stock, 260.0)
            self.assertEqual(fac1_proc.approved_incoming_transfers, 50.0)
            self.assertEqual(fac1_proc.inventory_position, 20.0)
            self.assertEqual(fac1_proc.recommended_order_quantity, 240)
            self.assertEqual(fac1_proc.procurement_status, "REORDER_NOW")

            wh_proc = (
                db.query(ProcurementRecommendation)
                .filter_by(facility_id="FAC000", medicine_id="MED001")
                .one()
            )
            self.assertEqual(wh_proc.procurement_status, "NO_DEMAND")
            self.assertEqual(wh_proc.recommended_order_quantity, 0)
        finally:
            db.close()

    # --------------------------------------------------------
    # 2. APPROVAL / REJECTION FAILURE & VALIDATION SCENARIOS
    # --------------------------------------------------------

    def test_approval_validation_errors_and_duplicate_guard(self):
        hdrs = self._headers()

        self.assertEqual(
            self.client.post("/api/approvals/NON-EXISTENT/approve", json={"comments": "Ok"}, headers=hdrs).status_code,
            404,
        )
        self.assertEqual(
            self.client.post("/api/approvals/PROP-BAD-QTY/approve", json={"comments": "Ok"}, headers=hdrs).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/approvals/PROP-SAME-FAC/approve", json={"comments": "Ok"}, headers=hdrs).status_code,
            400,
        )
        self.assertEqual(
            self.client.post("/api/approvals/PROP-EXPIRED/approve", json={"comments": "Ok"}, headers=hdrs).status_code,
            400,
        )
        # Proposed 80 from 100 leaves 20 < 30% reserve (30)
        self.assertEqual(
            self.client.post("/api/approvals/PROP-RESERVE-FAIL/approve", json={"comments": "Ok"}, headers=hdrs).status_code,
            409,
        )
        # Reject requires comments >= 2 chars (min_length=2)
        self.assertEqual(
            self.client.post("/api/approvals/PROP-OK/reject", json={"comments": "x"}, headers=hdrs).status_code,
            422,
        )

        # Valid approval
        ok = self.client.post(
            "/api/approvals/PROP-OK/approve",
            json={"comments": "Approved for immediate dispatch."},
            headers=hdrs,
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        body = ok.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["status"], "APPROVED")

        # Duplicate approval blocked with 409
        dup = self.client.post(
            "/api/approvals/PROP-OK/approve",
            json={"comments": "Re-approving."},
            headers=hdrs,
        )
        self.assertEqual(dup.status_code, 409)

        # Verify persisted DB mutations
        db = self.SessionLocal()
        try:
            donor_batch = db.query(InventoryBatch).filter_by(batch_id="B-WH-100").one()
            self.assertEqual(donor_batch.quantity, 60)
            recipient_batches = (
                db.query(InventoryBatch)
                .filter(InventoryBatch.facility_id == "FAC001", InventoryBatch.batch_id != "B-FAC001-LOW")
                .all()
            )
            self.assertEqual(len(recipient_batches), 1)
            self.assertEqual(recipient_batches[0].quantity, 40)
            self.assertEqual(db.query(ApprovalHistory).filter_by(proposal_id="PROP-OK", action="APPROVED").count(), 1)
            self.assertGreaterEqual(db.query(Notification).count(), 1)
        finally:
            db.close()

    def test_reject_workflow_leaves_inventory_unchanged(self):
        hdrs = self._headers()
        rej = self.client.post(
            "/api/approvals/PROP-RESERVE-FAIL/reject",
            json={"comments": "Exceeds 30% warehouse reserve."},
            headers=hdrs,
        )
        self.assertEqual(rej.status_code, 200)
        self.assertEqual(rej.json()["status"], "REJECTED")

        # Re-rejecting or approving rejected proposal must fail with 409
        self.assertEqual(
            self.client.post(
                "/api/approvals/PROP-RESERVE-FAIL/approve",
                json={"comments": "Retry"},
                headers=hdrs,
            ).status_code,
            409,
        )

        db = self.SessionLocal()
        try:
            donor_batch = db.query(InventoryBatch).filter_by(batch_id="B-WH-100").one()
            self.assertEqual(donor_batch.quantity, 100)
            history = db.query(ApprovalHistory).filter_by(proposal_id="PROP-RESERVE-FAIL").one()
            self.assertEqual(history.action, "REJECTED")
        finally:
            db.close()

    def test_approval_rolls_back_atomically_if_refresh_fails(self):
        with patch(
            "app.api.approvals.refresh_inventory_intelligence",
            side_effect=RuntimeError("Simulated intelligence refresh failure"),
        ):
            resp = self.client.post(
                "/api/approvals/PROP-OK/approve",
                json={"comments": "Should roll back atomically"},
                headers=self._headers(),
            )
        self.assertEqual(resp.status_code, 500)

        db = self.SessionLocal()
        try:
            proposal = db.query(TransferProposal).filter_by(proposal_id="PROP-OK").one()
            self.assertEqual(proposal.status, "PENDING_APPROVAL")
            donor_batch = db.query(InventoryBatch).filter_by(batch_id="B-WH-100").one()
            self.assertEqual(donor_batch.quantity, 100)
            recipient_added = (
                db.query(InventoryBatch)
                .filter(InventoryBatch.facility_id == "FAC001", InventoryBatch.batch_id != "B-FAC001-LOW")
                .count()
            )
            self.assertEqual(recipient_added, 0)
            self.assertEqual(db.query(ApprovalHistory).count(), 0)
            self.assertEqual(db.query(Notification).count(), 0)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
