import os
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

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
    PasswordResetToken,
    ProcurementRecommendation,
    StockoutPrediction,
    TransferProposal,
    User,
)
from app.services.demo_accounts import get_demo_email_for_role
from app.services.security import (
    create_access_token,
    decode_access_token,
    hash_password,
)


class TestRecruiterDemoAccess(unittest.TestCase):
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
        auth_api.clear_demo_login_rate_limit()
        auth_api.clear_reset_rate_limit()

        db = self.SessionLocal()
        for model in (
            PasswordResetToken,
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
                    name="Urban Health Centre Patamata",
                    type="Urban Health Centre",
                    area="Patamata",
                    latitude=16.4990,
                    longitude=80.6680,
                    is_warehouse=False,
                ),
            ]
        )

        db.add(
            Medicine(
                id="MED001",
                name="Paracetamol 500mg",
                category="Analgesic",
                unit="Tablet",
                lead_time_days=5,
            )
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

        db.add(
            TransferProposal(
                proposal_id="PROP-WH-TO-FAC003",
                donor_facility_id="FAC000",
                donor_facility_name="Central Warehouse",
                recipient_facility_id="FAC003",
                recipient_facility_name="Urban Health Centre Patamata",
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
            )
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
                    facility_name="Urban Health Centre Patamata",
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
                    id=101,
                    facility_id="FAC001",
                    medicine_id="MED001",
                    title="Critical Stockout: Paracetamol 500mg",
                    message="District Hospital alert",
                    severity="WARNING",
                    channel="IN_APP",
                    is_read=False,
                ),
                Notification(
                    id=102,
                    facility_id="FAC003",
                    medicine_id="MED001",
                    title="Procurement Required: Paracetamol 500mg",
                    message="Patamata UHC reorder alert",
                    severity="CRITICAL",
                    channel="IN_APP",
                    is_read=False,
                ),
            ]
        )

        db.add(
            User(
                id="normal-admin-1",
                email="admin@mediraksha.local",
                full_name="Production District Admin",
                password_hash=hash_password("RealAdmin#Pass123"),
                role="DISTRICT_ADMIN",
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
        auth_api.clear_login_rate_limit()
        auth_api.clear_demo_login_rate_limit()
        auth_api.clear_reset_rate_limit()

    def _demo_login(self, role: str) -> dict:
        resp = self.client.post("/api/auth/demo-login", json={"role": role})
        self.assertEqual(resp.status_code, 200, msg=resp.text)
        return resp.json()

    def test_demo_login_all_four_roles_jwt_me_and_logout(self):
        expected = {
            "DISTRICT_ADMIN": None,
            "DISTRICT_PHARMACIST": None,
            "FACILITY_PHARMACIST": "FAC003",
            "PROCUREMENT_OFFICER": None,
        }

        for role, expected_facility in expected.items():
            resp = self.client.post("/api/auth/demo-login", json={"role": role})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.headers.get("cache-control"), "no-store")
            data = resp.json()

            self.assertTrue(data["success"])
            self.assertTrue(data["demo_mode"])
            self.assertEqual(data["token_type"], "bearer")
            self.assertTrue(data["access_token"])
            self.assertEqual(data["user"]["role"], role)
            self.assertEqual(data["user"]["facility_id"], expected_facility)
            self.assertTrue(data["user"]["is_demo"])
            self.assertNotIn("password_hash", data["user"])

            payload = decode_access_token(data["access_token"])
            self.assertEqual(payload["sub"], data["user"]["id"])
            self.assertTrue(payload.get("demo"))

            headers = {"Authorization": f"Bearer {data['access_token']}"}
            me_resp = self.client.get("/api/auth/me", headers=headers)
            self.assertEqual(me_resp.status_code, 200)
            me_data = me_resp.json()
            self.assertTrue(me_data["demo_mode"])
            self.assertTrue(me_data["user"]["is_demo"])
            self.assertEqual(me_data["user"]["role"], role)

            logout_resp = self.client.post("/api/auth/logout", headers=headers)
            self.assertEqual(logout_resp.status_code, 200)
            self.assertTrue(logout_resp.json()["success"])

            # Expired demo JWT must be rejected with 401
            expired = create_access_token(
                data["user"]["id"],
                expires_delta=timedelta(minutes=-1),
                extra_claims={"demo": True},
            )
            self.assertEqual(
                self.client.get(
                    "/api/auth/me",
                    headers={"Authorization": f"Bearer {expired}"},
                ).status_code,
                401,
            )

    def test_demo_login_input_validation_and_secret_protection(self):
        bad_role = self.client.post("/api/auth/demo-login", json={"role": "SUPERUSER"})
        self.assertEqual(bad_role.status_code, 422)

        extra_field = self.client.post(
            "/api/auth/demo-login",
            json={"role": "DISTRICT_ADMIN", "email": "admin@mediraksha.local"},
        )
        self.assertEqual(extra_field.status_code, 422)

        # Ensure a demo login never returns or uses the production admin account
        demo_admin = self._demo_login("DISTRICT_ADMIN")
        self.assertNotEqual(demo_admin["user"]["email"], "admin@mediraksha.local")
        self.assertEqual(demo_admin["user"]["email"], get_demo_email_for_role("DISTRICT_ADMIN"))

        # Guessing password against a demo account via normal login must fail
        guessed = self.client.post(
            "/api/auth/login",
            json={
                "email": demo_admin["user"]["email"],
                "password": "AnyGuessedPassword#123",
            },
        )
        self.assertEqual(guessed.status_code, 401)

    def test_demo_rbac_and_facility_isolation_for_all_roles(self):
        # District Admin & District Pharmacist read access
        for role in ("DISTRICT_ADMIN", "DISTRICT_PHARMACIST"):
            token = self._demo_login(role)["access_token"]
            hdrs = {"Authorization": f"Bearer {token}"}
            for path in (
                "/api/dashboard/summary",
                "/api/stockouts/",
                "/api/expiry/",
                "/api/transfers/",
                "/api/approvals/history",
                "/api/procurement/",
                "/api/forecasts/",
                "/api/inventory/",
                "/api/facilities",
                "/api/medicines",
                "/api/notifications/",
            ):
                res = self.client.get(path, headers=hdrs)
                self.assertEqual(res.status_code, 200, msg=f"{role} {path} -> {res.text}")

        # Facility Pharmacist scoped strictly to FAC003
        fac_token = self._demo_login("FACILITY_PHARMACIST")["access_token"]
        fac_hdrs = {"Authorization": f"Bearer {fac_token}"}
        self.assertEqual(self.client.get("/api/dashboard/summary", headers=fac_hdrs).status_code, 200)
        self.assertEqual(self.client.get("/api/approvals/history", headers=fac_hdrs).status_code, 403)
        self.assertEqual(self.client.get("/api/stockouts/?facility_id=FAC001", headers=fac_hdrs).status_code, 403)
        self.assertEqual(self.client.get("/api/procurement/facility/FAC001", headers=fac_hdrs).status_code, 403)

        fac_stockouts = self.client.get("/api/stockouts/", headers=fac_hdrs).json()["stockouts"]
        self.assertTrue(fac_stockouts)
        self.assertTrue(all(r["facility_id"] == "FAC003" for r in fac_stockouts))

        # Procurement Officer blocked from clinical & approval routes
        proc_token = self._demo_login("PROCUREMENT_OFFICER")["access_token"]
        proc_hdrs = {"Authorization": f"Bearer {proc_token}"}
        for forbidden in (
            "/api/stockouts/",
            "/api/expiry/",
            "/api/transfers/",
            "/api/transfers/pending",
            "/api/approvals/history",
        ):
            self.assertEqual(
                self.client.get(forbidden, headers=proc_hdrs).status_code,
                403,
                msg=f"Procurement demo should get 403 on {forbidden}",
            )

        for allowed in (
            "/api/dashboard/summary",
            "/api/procurement/",
            "/api/forecasts/",
            "/api/inventory/",
            "/api/facilities",
            "/api/medicines",
            "/api/notifications/",
        ):
            self.assertEqual(
                self.client.get(allowed, headers=proc_hdrs).status_code,
                200,
                msg=f"Procurement demo failed on {allowed}",
            )

        # AI Chatbot and AI Explain respect RBAC in demo mode
        with patch("app.api.chatbot.generate_ai_explanation", return_value="Demo chatbot reply."):
            blocked_chat = self.client.post(
                "/api/chatbot/ask",
                json={"question": "Which medicines have critical stockouts?"},
                headers=proc_hdrs,
            )
            self.assertEqual(blocked_chat.status_code, 403)

            allowed_chat = self.client.post(
                "/api/chatbot/ask",
                json={"question": "What procurement orders are needed?"},
                headers=proc_hdrs,
            )
            self.assertEqual(allowed_chat.status_code, 200)

        with patch("app.api.ai.generate_ai_explanation", return_value="Demo AI explanation."):
            cross_ai = self.client.post(
                "/api/ai/explain",
                json={"category": "stockout", "facility_id": "FAC001", "medicine_id": "MED001"},
                headers=fac_hdrs,
            )
            self.assertEqual(cross_ai.status_code, 403)

            own_ai = self.client.post(
                "/api/ai/explain",
                json={"category": "stockout", "facility_id": "FAC003", "medicine_id": "MED001"},
                headers=fac_hdrs,
            )
            self.assertEqual(own_ai.status_code, 200)

    def test_demo_accounts_blocked_from_write_and_password_reset_operations(self):
        for role in (
            "DISTRICT_ADMIN",
            "DISTRICT_PHARMACIST",
            "FACILITY_PHARMACIST",
            "PROCUREMENT_OFFICER",
        ):
            login_data = self._demo_login(role)
            hdrs = {"Authorization": f"Bearer {login_data['access_token']}"}

            # All mutating inventory/approval/notification operations must return 403
            self.assertEqual(
                self.client.post(
                    "/api/approvals/PROP-WH-TO-FAC003/approve",
                    json={"comments": "Attempt in demo"},
                    headers=hdrs,
                ).status_code,
                403,
                msg=f"{role} approve should be 403",
            )
            self.assertEqual(
                self.client.post(
                    "/api/approvals/PROP-WH-TO-FAC003/reject",
                    json={"comments": "Attempt in demo"},
                    headers=hdrs,
                ).status_code,
                403,
                msg=f"{role} reject should be 403",
            )
            self.assertEqual(
                self.client.post("/api/notifications/generate", headers=hdrs).status_code,
                403,
                msg=f"{role} generate notifications should be 403",
            )
            self.assertEqual(
                self.client.patch("/api/notifications/102/read", headers=hdrs).status_code,
                403,
                msg=f"{role} mark read should be 403",
            )
            self.assertEqual(
                self.client.patch("/api/notifications/read-all", headers=hdrs).status_code,
                403,
                msg=f"{role} mark read-all should be 403",
            )

            # Password reset for demo emails must be rejected with 403
            with patch.dict(os.environ, {"RESET_EMAIL_MODE": "console"}, clear=False):
                fp = self.client.post(
                    "/api/auth/forgot-password",
                    json={"email": login_data["user"]["email"]},
                )
                self.assertEqual(fp.status_code, 403)

        # Even if a reset token row existed for a demo user, /reset-password must reject it
        db = self.SessionLocal()
        demo_user = db.query(User).filter(User.email == get_demo_email_for_role("DISTRICT_ADMIN")).first()
        raw_token = auth_api.generate_reset_token()
        db.add(
            PasswordResetToken(
                token_hash=auth_api.hash_reset_token(raw_token),
                user_id=demo_user.id,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
                used_at=None,
            )
        )
        db.commit()

        proposal = db.query(TransferProposal).filter(TransferProposal.proposal_id == "PROP-WH-TO-FAC003").first()
        self.assertEqual(proposal.status, "PENDING_APPROVAL")
        unread_count = db.query(Notification).filter(Notification.is_read.is_(False)).count()
        self.assertEqual(unread_count, 2)
        db.close()

        rp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": "NewStrong#Password99",
                "confirm_password": "NewStrong#Password99",
            },
        )
        self.assertEqual(rp.status_code, 403)

    def test_normal_user_authentication_and_write_workflows_remain_intact(self):
        login_resp = self.client.post(
            "/api/auth/login",
            json={"email": "admin@mediraksha.local", "password": "RealAdmin#Pass123"},
        )
        self.assertEqual(login_resp.status_code, 200)
        login_data = login_resp.json()
        self.assertFalse(login_data["demo_mode"])
        self.assertFalse(login_data["user"]["is_demo"])

        payload = decode_access_token(login_data["access_token"])
        self.assertNotIn("demo", payload)

        hdrs = {"Authorization": f"Bearer {login_data['access_token']}"}
        approve_resp = self.client.post(
            "/api/approvals/PROP-WH-TO-FAC003/approve",
            json={"comments": "Normal admin approval"},
            headers=hdrs,
        )
        self.assertEqual(approve_resp.status_code, 200, msg=approve_resp.text)
        self.assertTrue(approve_resp.json()["success"])

        mark_all = self.client.patch("/api/notifications/read-all", headers=hdrs)
        self.assertEqual(mark_all.status_code, 200)

    @patch.dict(
        os.environ,
        {
            "DEMO_LOGIN_RATE_LIMIT_MAX_REQUESTS": "3",
            "DEMO_LOGIN_RATE_LIMIT_WINDOW_SECONDS": "60",
        },
        clear=False,
    )
    def test_demo_login_rate_limiting_disabled_flag_and_inactive_user(self):
        for role in ("DISTRICT_ADMIN", "DISTRICT_PHARMACIST", "FACILITY_PHARMACIST"):
            resp = self.client.post("/api/auth/demo-login", json={"role": role})
            self.assertEqual(resp.status_code, 200)

        blocked = self.client.post(
            "/api/auth/demo-login",
            json={"role": "PROCUREMENT_OFFICER"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("retry-after", blocked.headers)

        auth_api.clear_demo_login_rate_limit()

        with patch.dict(os.environ, {"DEMO_ACCESS_ENABLED": "false"}, clear=False):
            disabled_resp = self.client.post(
                "/api/auth/demo-login",
                json={"role": "DISTRICT_ADMIN"},
            )
            self.assertEqual(disabled_resp.status_code, 403)

        db = self.SessionLocal()
        demo_admin = db.query(User).filter(User.email == get_demo_email_for_role("DISTRICT_ADMIN")).first()
        demo_admin.is_active = False
        db.commit()
        db.close()

        inactive_resp = self.client.post(
            "/api/auth/demo-login",
            json={"role": "DISTRICT_ADMIN"},
        )
        self.assertEqual(inactive_resp.status_code, 403)


if __name__ == "__main__":
    unittest.main()
