import unittest
from datetime import date, timedelta
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import auth as auth_api
from app.database import Base, get_db
from app.main import app
from app.models.models import (
    ApprovalHistory,
    DemandForecast,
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
from app.services.security import (
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
    create_access_token,
    hash_password,
)


class TestRbacAndAuthPhase4(unittest.TestCase):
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
            DemandForecast,
            ExpiryIntelligence,
            StockoutPrediction,
            InventoryBatch,
            User,
            Medicine,
            Facility,
        ):
            db.query(model).delete()

        today = date.today()

        db.add_all(
            [
                Facility(
                    id="FAC000",
                    name="Central Warehouse",
                    type="District Warehouse",
                    area="Vijayawada",
                    latitude=16.5062,
                    longitude=80.6480,
                    is_warehouse=True,
                ),
                Facility(
                    id="FAC001",
                    name="District Hospital",
                    type="District Hospital",
                    area="Vijayawada",
                    latitude=16.5100,
                    longitude=80.6400,
                    is_warehouse=False,
                ),
                Facility(
                    id="FAC003",
                    name="Patamata UHC",
                    type="Urban Health Centre",
                    area="Patamata",
                    latitude=16.4950,
                    longitude=80.6650,
                    is_warehouse=False,
                ),
            ]
        )

        db.add_all(
            [
                Medicine(
                    id="MED001",
                    name="Paracetamol 500mg",
                    category="Analgesic",
                    unit="Tablet",
                    lead_time_days=5,
                ),
                Medicine(
                    id="MED002",
                    name="Amoxicillin 250mg",
                    category="Antibiotic",
                    unit="Capsule",
                    lead_time_days=7,
                ),
            ]
        )

        db.add_all(
            [
                InventoryBatch(
                    batch_id="B-FAC000-01",
                    facility_id="FAC000",
                    medicine_id="MED001",
                    quantity=500,
                    expiry_date=today + timedelta(days=120),
                    received_date=today - timedelta(days=10),
                ),
                InventoryBatch(
                    batch_id="B-FAC001-01",
                    facility_id="FAC001",
                    medicine_id="MED001",
                    quantity=120,
                    expiry_date=today + timedelta(days=45),
                    received_date=today - timedelta(days=5),
                ),
                InventoryBatch(
                    batch_id="B-FAC003-01",
                    facility_id="FAC003",
                    medicine_id="MED001",
                    quantity=30,
                    expiry_date=today + timedelta(days=20),
                    received_date=today - timedelta(days=5),
                ),
            ]
        )

        db.add_all(
            [
                StockoutPrediction(
                    facility_id="FAC001",
                    medicine_id="MED001",
                    available_stock=120,
                    average_daily_demand=10,
                    days_of_stock=12.0,
                    predicted_stockout_date=today + timedelta(days=12),
                    risk_level="WARNING",
                ),
                StockoutPrediction(
                    facility_id="FAC003",
                    medicine_id="MED001",
                    available_stock=30,
                    average_daily_demand=10,
                    days_of_stock=3.0,
                    predicted_stockout_date=today + timedelta(days=3),
                    risk_level="CRITICAL",
                ),
            ]
        )

        db.add_all(
            [
                ExpiryIntelligence(
                    batch_id="B-FAC001-01",
                    facility_id="FAC001",
                    medicine_id="MED001",
                    current_quantity=120,
                    daily_demand=2,
                    expiry_date=today + timedelta(days=45),
                    days_to_expiry=45,
                    predicted_expiry_waste=30,
                    expiry_risk="MEDIUM",
                    recommendation="MONITOR_BATCH",
                ),
                ExpiryIntelligence(
                    batch_id="B-FAC003-01",
                    facility_id="FAC003",
                    medicine_id="MED001",
                    current_quantity=30,
                    daily_demand=1,
                    expiry_date=today + timedelta(days=20),
                    days_to_expiry=20,
                    predicted_expiry_waste=10,
                    expiry_risk="HIGH",
                    recommendation="PRIORITIZE_REDISTRIBUTION",
                ),
            ]
        )

        db.add_all(
            [
                TransferProposal(
                    proposal_id="PROP-WH-TO-FAC001",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC001",
                    recipient_facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-FAC000-01",
                    proposed_quantity=40,
                    donor_stock_before_transfer=500,
                    donor_remaining_stock=460,
                    recipient_stock_before_transfer=120,
                    recipient_stock_after_transfer=160,
                    recipient_days_of_stock=12.0,
                    recipient_days_after_transfer=16.0,
                    distance_km=5.0,
                    travel_time_hours=0.7,
                    arrival_date=today + timedelta(days=1),
                    expiry_date=today + timedelta(days=120),
                    days_to_expiry=120,
                    shelf_life_on_arrival_days=119,
                    expiry_feasible_quantity=100,
                    estimated_consumption_before_expiry=40,
                    expiry_feasibility="FEASIBLE",
                    reason="Routine replenishment.",
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
                TransferProposal(
                    proposal_id="PROP-WH-TO-FAC003",
                    donor_facility_id="FAC000",
                    donor_facility_name="Central Warehouse",
                    recipient_facility_id="FAC003",
                    recipient_facility_name="Patamata UHC",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    batch_id="B-FAC000-01",
                    proposed_quantity=30,
                    donor_stock_before_transfer=500,
                    donor_remaining_stock=470,
                    recipient_stock_before_transfer=30,
                    recipient_stock_after_transfer=60,
                    recipient_days_of_stock=3.0,
                    recipient_days_after_transfer=6.0,
                    distance_km=6.0,
                    travel_time_hours=0.8,
                    arrival_date=today + timedelta(days=1),
                    expiry_date=today + timedelta(days=120),
                    days_to_expiry=120,
                    shelf_life_on_arrival_days=119,
                    expiry_feasible_quantity=100,
                    estimated_consumption_before_expiry=30,
                    expiry_feasibility="FEASIBLE",
                    reason="Critical shortage cover.",
                    generated_date=today,
                    status="PENDING_APPROVAL",
                ),
            ]
        )

        db.add_all(
            [
                ProcurementRecommendation(
                    facility_id="FAC001",
                    facility_name="District Hospital",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    current_stock=120,
                    average_daily_demand=10,
                    lead_time_days=5,
                    safety_stock_days=7,
                    review_period_days=14,
                    reorder_point=120,
                    target_stock=260,
                    approved_incoming_transfers=0,
                    approved_outgoing_transfers=0,
                    inventory_position=120,
                    recommended_order_quantity=140,
                    procurement_status="REORDER_NOW",
                ),
                ProcurementRecommendation(
                    facility_id="FAC003",
                    facility_name="Patamata UHC",
                    medicine_id="MED001",
                    medicine_name="Paracetamol 500mg",
                    current_stock=30,
                    average_daily_demand=10,
                    lead_time_days=5,
                    safety_stock_days=7,
                    review_period_days=14,
                    reorder_point=120,
                    target_stock=260,
                    approved_incoming_transfers=0,
                    approved_outgoing_transfers=0,
                    inventory_position=30,
                    recommended_order_quantity=230,
                    procurement_status="REORDER_NOW",
                ),
            ]
        )

        db.add_all(
            [
                DemandForecast(
                    facility_id="FAC001",
                    medicine_id="MED001",
                    forecast_date=today + timedelta(days=1),
                    predicted_demand=10.5,
                    model_used="Holt-Winters",
                    forecast_horizon_day=1,
                    data_type="FORECAST",
                ),
                DemandForecast(
                    facility_id="FAC003",
                    medicine_id="MED001",
                    forecast_date=today + timedelta(days=1),
                    predicted_demand=9.2,
                    model_used="Holt-Winters",
                    forecast_horizon_day=1,
                    data_type="FORECAST",
                ),
            ]
        )

        db.add_all(
            [
                Notification(
                    facility_id="FAC001",
                    medicine_id="MED001",
                    title="FAC001 Notice",
                    message="FAC001 test notice",
                    severity="WARNING",
                    channel="IN_APP",
                    is_read=False,
                ),
                Notification(
                    facility_id="FAC003",
                    medicine_id="MED001",
                    title="FAC003 Notice",
                    message="FAC003 test notice",
                    severity="CRITICAL",
                    channel="IN_APP",
                    is_read=False,
                ),
            ]
        )

        pw_hash = hash_password("StrongPass#1234")
        db.add_all(
            [
                User(
                    id="u-admin",
                    email="admin@mediraksha.local",
                    full_name="District Admin",
                    password_hash=pw_hash,
                    role="DISTRICT_ADMIN",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-dpharm",
                    email="dpharm@mediraksha.local",
                    full_name="District Pharmacist",
                    password_hash=pw_hash,
                    role="DISTRICT_PHARMACIST",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-fpharm",
                    email="fpharm@mediraksha.local",
                    full_name="Patamata Pharmacist",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id="FAC003",
                    is_active=True,
                ),
                User(
                    id="u-proc",
                    email="proc@mediraksha.local",
                    full_name="Procurement Officer",
                    password_hash=pw_hash,
                    role="PROCUREMENT_OFFICER",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-unassigned",
                    email="unassigned@mediraksha.local",
                    full_name="Unassigned Pharmacist",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-inactive",
                    email="inactive@mediraksha.local",
                    full_name="Inactive User",
                    password_hash=pw_hash,
                    role="DISTRICT_PHARMACIST",
                    facility_id=None,
                    is_active=False,
                ),
            ]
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

    def _headers(self, user_id: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user_id)}"}

    # --------------------------------------------------------
    # 1. AUTHENTICATION & JWT VALIDATION
    # --------------------------------------------------------

    def test_unauthenticated_requests_rejected(self):
        for method, path in [
            ("GET", "/api/auth/me"),
            ("GET", "/api/dashboard/summary"),
            ("GET", "/api/stockouts/"),
            ("GET", "/api/expiry/"),
            ("GET", "/api/transfers/"),
            ("GET", "/api/procurement/"),
            ("GET", "/api/forecasts/"),
            ("GET", "/api/inventory/"),
            ("GET", "/api/notifications/"),
        ]:
            resp = self.client.request(method, path)
            self.assertIn(resp.status_code, (401, 403), msg=f"{path} returned {resp.status_code}")

    def test_jwt_expiry_tampered_missing_sub_and_inactive_user(self):
        expired_token = create_access_token("u-admin", expires_delta=timedelta(minutes=-2))
        self.assertEqual(
            self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code,
            401,
        )

        tampered = jwt.encode({"sub": "u-admin", "type": "access"}, "wrong-secret-key-01234567890123456789", algorithm=JWT_ALGORITHM)
        self.assertEqual(
            self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code,
            401,
        )

        no_sub = jwt.encode({"type": "access"}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
        self.assertEqual(
            self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {no_sub}"}).status_code,
            401,
        )

        self.assertEqual(
            self.client.get("/api/auth/me", headers=self._headers("u-inactive")).status_code,
            403,
        )

    def test_me_and_logout_endpoints(self):
        me = self.client.get("/api/auth/me", headers=self._headers("u-fpharm"))
        self.assertEqual(me.status_code, 200)
        body = me.json()
        self.assertEqual(body["user"]["role"], "FACILITY_PHARMACIST")
        self.assertEqual(body["user"]["facility_id"], "FAC003")

        out = self.client.post("/api/auth/logout", headers=self._headers("u-fpharm"))
        self.assertEqual(out.status_code, 200)
        self.assertTrue(out.json()["success"])

    # --------------------------------------------------------
    # 2. ALL 4 ROLES RBAC MATRIX
    # --------------------------------------------------------

    def test_procurement_officer_blocked_from_clinical_and_approval_routes(self):
        proc_headers = self._headers("u-proc")

        forbidden_gets = [
            "/api/stockouts/",
            "/api/stockouts/critical",
            "/api/expiry/",
            "/api/expiry/high-risk",
            "/api/expiry/summary",
            "/api/transfers/",
            "/api/transfers/pending",
            "/api/transfers/summary",
            "/api/approvals/history",
        ]
        for path in forbidden_gets:
            resp = self.client.get(path, headers=proc_headers)
            self.assertEqual(resp.status_code, 403, msg=f"Expected 403 on {path}, got {resp.status_code}")

        self.assertEqual(
            self.client.post(
                "/api/approvals/PROP-WH-TO-FAC001/approve",
                json={"comments": "Trying"},
                headers=proc_headers,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/notifications/generate",
                headers=proc_headers,
            ).status_code,
            403,
        )

        for allowed_path in [
            "/api/procurement/",
            "/api/procurement/summary",
            "/api/forecasts/",
            "/api/forecasts/summary",
            "/api/inventory/",
            "/api/dashboard/summary",
            "/api/facilities",
            "/api/medicines",
            "/api/notifications/",
            "/api/notifications/summary",
        ]:
            resp = self.client.get(allowed_path, headers=proc_headers)
            self.assertEqual(resp.status_code, 200, msg=f"Expected 200 on {allowed_path}, got {resp.status_code}: {resp.text}")

    def test_clinical_roles_allowed_and_approval_roles_enforced(self):
        for uid in ("u-admin", "u-dpharm", "u-fpharm"):
            hdrs = self._headers(uid)
            for path in (
                "/api/stockouts/",
                "/api/expiry/",
                "/api/transfers/",
                "/api/procurement/",
                "/api/forecasts/",
                "/api/dashboard/summary",
            ):
                resp = self.client.get(path, headers=hdrs)
                self.assertEqual(resp.status_code, 200, msg=f"{uid} failed {path}: {resp.text}")

        # Approval history is restricted to APPROVAL_ROLES (DISTRICT_ADMIN, DISTRICT_PHARMACIST)
        for uid in ("u-admin", "u-dpharm"):
            self.assertEqual(
                self.client.get("/api/approvals/history", headers=self._headers(uid)).status_code,
                200,
            )

        # Facility pharmacist cannot inspect approval history, approve, reject, or trigger district notifications
        f_hdrs = self._headers("u-fpharm")
        self.assertEqual(self.client.get("/api/approvals/history", headers=f_hdrs).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/approvals/PROP-WH-TO-FAC003/approve",
                json={"comments": "Not permitted"},
                headers=f_hdrs,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/approvals/PROP-WH-TO-FAC003/reject",
                json={"comments": "Not permitted"},
                headers=f_hdrs,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/notifications/generate", headers=f_hdrs).status_code,
            403,
        )

        # Notifications generate + read/mark-read workflow works on clean schema for DISTRICT_PHARMACIST
        d_hdrs = self._headers("u-dpharm")
        gen = self.client.post("/api/notifications/generate", headers=d_hdrs)
        self.assertEqual(gen.status_code, 200, gen.text)
        self.assertTrue(gen.json()["success"])

        notif_list = self.client.get("/api/notifications/", headers=d_hdrs)
        self.assertEqual(notif_list.status_code, 200)
        data = notif_list.json()["data"]
        self.assertTrue(any("PRIORITIZE_REDISTRIBUTION" in n["message"] for n in data))

        first_id = data[0]["id"]
        self.assertEqual(
            self.client.patch(f"/api/notifications/{first_id}/read", headers=d_hdrs).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch("/api/notifications/read-all", headers=d_hdrs).status_code,
            200,
        )

    def test_chatbot_and_ai_explain_rbac_and_scoping(self):
        with patch(
            "app.api.chatbot.generate_ai_explanation",
            return_value="Grounded chatbot summary.",
        ):
            # Procurement officer blocked on clinical intents
            for q in (
                "Which medicines have critical stockouts?",
                "Which batches are expiring soon?",
                "What transfers are pending approval?",
            ):
                resp = self.client.post(
                    "/api/chatbot/ask",
                    json={"question": q},
                    headers=self._headers("u-proc"),
                )
                self.assertEqual(resp.status_code, 403, msg=f"Query {q!r} should return 403")

            # Procurement officer allowed on procurement/forecast/summary
            ok_resp = self.client.post(
                "/api/chatbot/ask",
                json={"question": "What procurement orders are needed now?"},
                headers=self._headers("u-proc"),
            )
            self.assertEqual(ok_resp.status_code, 200)
            self.assertEqual(ok_resp.json()["identified_topic"], "procurement")

            # Clinical & facility users can query expiry intelligence via chatbot without SQL column errors
            exp_admin = self.client.post(
                "/api/chatbot/ask",
                json={"question": "Which batches are expiring soon?"},
                headers=self._headers("u-admin"),
            )
            self.assertEqual(exp_admin.status_code, 200, exp_admin.text)
            self.assertEqual(exp_admin.json()["identified_topic"], "expiry")

            exp_fac = self.client.post(
                "/api/chatbot/ask",
                json={"question": "Show high expiry risk medicines"},
                headers=self._headers("u-fpharm"),
            )
            self.assertEqual(exp_fac.status_code, 200, exp_fac.text)
            self.assertEqual(exp_fac.json()["identified_topic"], "expiry")

        with patch(
            "app.api.ai.generate_ai_explanation",
            return_value="Stockout analysis.",
        ):
            # Facility pharmacist blocked on cross-facility AI explanation
            cross = self.client.post(
                "/api/ai/explain",
                json={"category": "stockout", "facility_id": "FAC001", "medicine_id": "MED001"},
                headers=self._headers("u-fpharm"),
            )
            self.assertEqual(cross.status_code, 403)

            own = self.client.post(
                "/api/ai/explain",
                json={"category": "stockout", "facility_id": "FAC003", "medicine_id": "MED001"},
                headers=self._headers("u-fpharm"),
            )
            self.assertEqual(own.status_code, 200)

    # --------------------------------------------------------
    # 3. FACILITY-LEVEL ISOLATION (FACILITY_PHARMACIST)
    # --------------------------------------------------------

    def test_unassigned_facility_pharmacist_blocked_everywhere(self):
        unassigned = self._headers("u-unassigned")
        for path in (
            "/api/stockouts/",
            "/api/expiry/",
            "/api/transfers/",
            "/api/procurement/",
            "/api/forecasts/",
            "/api/inventory/",
            "/api/dashboard/summary",
            "/api/notifications/",
            "/api/facilities",
        ):
            resp = self.client.get(path, headers=unassigned)
            self.assertEqual(resp.status_code, 403, msg=f"Unassigned pharmacist on {path} -> {resp.status_code}")

    def test_facility_pharmacist_data_isolation_and_cross_facility_403(self):
        f_hdrs = self._headers("u-fpharm")

        # Cross-facility queries must be rejected with 403
        for path in (
            "/api/stockouts/?facility_id=FAC001",
            "/api/expiry/?facility_id=FAC001",
            "/api/transfers/?facility_id=FAC001",
            "/api/procurement/?facility_id=FAC001",
            "/api/procurement/facility/FAC001",
            "/api/forecasts/?facility_id=FAC001",
        ):
            resp = self.client.get(path, headers=f_hdrs)
            self.assertEqual(resp.status_code, 403, msg=f"Cross-facility {path} should return 403, got {resp.status_code}")

        # /api/inventory/ and /api/notifications/ enforce current_user.facility_id scoping
        inv_resp = self.client.get("/api/inventory/?facility_id=FAC001", headers=f_hdrs)
        self.assertEqual(inv_resp.status_code, 200)
        inv_rows = inv_resp.json()["data"]
        self.assertTrue(inv_rows)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in inv_rows))

        notif_resp = self.client.get("/api/notifications/?facility_id=FAC001", headers=f_hdrs)
        self.assertEqual(notif_resp.status_code, 200)
        notif_rows = notif_resp.json()["data"]
        self.assertTrue(notif_rows)
        self.assertTrue(all(n["facility_id"] in ("FAC003", None) for n in notif_rows))

        # Default (unfiltered) responses must return strictly FAC003 records
        stockouts = self.client.get("/api/stockouts/", headers=f_hdrs).json()["stockouts"]
        self.assertTrue(stockouts)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in stockouts))

        expiry = self.client.get("/api/expiry/", headers=f_hdrs).json()["data"]
        self.assertTrue(expiry)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in expiry))

        transfers = self.client.get("/api/transfers/", headers=f_hdrs).json()["data"]
        self.assertTrue(transfers)
        self.assertTrue(
            all(r["donor_facility_id"] == "FAC003" or r["recipient_facility_id"] == "FAC003" for r in transfers)
        )

        procurement = self.client.get("/api/procurement/", headers=f_hdrs).json()["data"]
        self.assertTrue(procurement)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in procurement))

        forecasts = self.client.get("/api/forecasts/", headers=f_hdrs).json()["forecasts"]
        self.assertTrue(forecasts)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in forecasts))

        facilities = self.client.get("/api/facilities", headers=f_hdrs).json()["facilities"]
        self.assertEqual([f["id"] for f in facilities], ["FAC003"])

        notifications = self.client.get("/api/notifications/", headers=f_hdrs).json()["data"]
        self.assertTrue(notifications)
        self.assertTrue(all(n["facility_id"] == "FAC003" for n in notifications))


if __name__ == "__main__":
    unittest.main()
