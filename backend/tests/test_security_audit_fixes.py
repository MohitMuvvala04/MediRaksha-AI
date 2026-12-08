import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import ai as ai_api
from app.api import auth as auth_api
from app.api import chatbot as chatbot_api
from app.api import reference as reference_api
from app.database import Base, get_db
from app.main import app
from app.models.models import (
    ExpiryIntelligence,
    Facility,
    Medicine,
    ProcurementRecommendation,
    StockoutPrediction,
    TransferProposal,
    User,
)
from app.services.demo_accounts import (
    authenticate_demo_role,
    get_demo_email_for_role,
    resolve_demo_credential,
)
from app.services.rate_limit import SlidingWindowRateLimiter
from app.services.security import (
    JWT_SECRET_KEY,
    create_access_token,
    hash_password,
    verify_password,
)


class TestSecurityAuditFixes(unittest.TestCase):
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
        ai_api.clear_ai_rate_limit()
        chatbot_api.clear_chatbot_rate_limit()

        db = self.SessionLocal()
        for model in (
            TransferProposal,
            ProcurementRecommendation,
            ExpiryIntelligence,
            StockoutPrediction,
            User,
            Medicine,
            Facility,
        ):
            db.query(model).delete()

        today = date.today()
        db.add_all(
            [
                Facility(id="FAC000", name="Central Warehouse", type="Warehouse", area="Vijayawada", is_warehouse=True),
                Facility(id="FAC001", name="District Hospital", type="Hospital", area="Vijayawada", is_warehouse=False),
                Facility(id="FAC003", name="Patamata UHC", type="Urban Health Centre", area="Patamata", is_warehouse=False),
            ]
        )
        db.add(Medicine(id="MED001", name="Paracetamol 500mg", category="Analgesic", unit="Tablet", lead_time_days=5))
        db.add_all(
            [
                StockoutPrediction(
                    facility_id="FAC001",
                    medicine_id="MED001",
                    available_stock=100,
                    average_daily_demand=10,
                    days_of_stock=10,
                    predicted_stockout_date=today + timedelta(days=10),
                    risk_level="WARNING",
                ),
                StockoutPrediction(
                    facility_id="FAC003",
                    medicine_id="MED001",
                    available_stock=30,
                    average_daily_demand=10,
                    days_of_stock=3,
                    predicted_stockout_date=today + timedelta(days=3),
                    risk_level="CRITICAL",
                ),
            ]
        )
        db.add(
            ExpiryIntelligence(
                batch_id="B-FAC001-01",
                facility_id="FAC001",
                medicine_id="MED001",
                current_quantity=100,
                daily_demand=2,
                expiry_date=today + timedelta(days=30),
                days_to_expiry=30,
                predicted_expiry_waste=20,
                expiry_risk="HIGH",
                recommendation="TRANSFER_SURPLUS",
            )
        )
        db.add(
            TransferProposal(
                proposal_id="PROP-001",
                donor_facility_id="FAC000",
                donor_facility_name="Central Warehouse",
                recipient_facility_id="FAC003",
                recipient_facility_name="Patamata UHC",
                medicine_id="MED001",
                medicine_name="Paracetamol 500mg",
                proposed_quantity=30,
                distance_km=5.0,
                travel_time_hours=0.5,
                expiry_date=today + timedelta(days=90),
                days_to_expiry=90,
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
                    current_stock=100,
                    average_daily_demand=10,
                    lead_time_days=5,
                    safety_stock_days=7,
                    review_period_days=14,
                    reorder_point=120,
                    target_stock=260,
                    recommended_order_quantity=160,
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
                    recommended_order_quantity=230,
                    procurement_status="REORDER_NOW",
                ),
            ]
        )

        pw_hash = hash_password("StrongPass#1234")
        db.add_all(
            [
                User(
                    id="norm-admin",
                    email="norm.admin@mediraksha.local",
                    full_name="Normal Admin",
                    password_hash=pw_hash,
                    role="DISTRICT_ADMIN",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="norm-proc",
                    email="norm.proc@mediraksha.local",
                    full_name="Normal Procurement",
                    password_hash=pw_hash,
                    role="PROCUREMENT_OFFICER",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="norm-fac",
                    email="norm.fac@mediraksha.local",
                    full_name="Normal Facility",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id="FAC003",
                    is_active=True,
                ),
                User(
                    id="norm-fac-unassigned",
                    email="norm.unassigned@mediraksha.local",
                    full_name="Unassigned Facility",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id=None,
                    is_active=True,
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
        auth_api.clear_login_rate_limit()
        auth_api.clear_demo_login_rate_limit()
        auth_api.clear_reset_rate_limit()
        ai_api.clear_ai_rate_limit()
        chatbot_api.clear_chatbot_rate_limit()

    def _headers(self, user_id: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user_id)}"}

    def _demo_headers(self, role: str) -> dict[str, str]:
        resp = self.client.post("/api/auth/demo-login", json={"role": role})
        self.assertEqual(resp.status_code, 200, msg=resp.text)
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    # --------------------------------------------------------
    # PRIORITY 1: AI EXPLAIN RBAC
    # --------------------------------------------------------

    def test_priority1_procurement_officer_normal_and_demo_blocked_from_clinical_ai_explain(self):
        with patch("app.api.ai.generate_ai_explanation", return_value="Mocked explanation."):
            for hdrs in (self._headers("norm-proc"), self._demo_headers("PROCUREMENT_OFFICER")):
                for forbidden_payload in (
                    {"category": "stockout", "facility_id": "FAC001", "medicine_id": "MED001"},
                    {"category": "expiry", "facility_id": "FAC001", "medicine_id": "MED001"},
                    {"category": "transfer", "proposal_id": "PROP-001"},
                ):
                    resp = self.client.post("/api/ai/explain", json=forbidden_payload, headers=hdrs)
                    self.assertEqual(resp.status_code, 403, msg=f"Expected 403 for {forbidden_payload}, got {resp.status_code}")

                ok = self.client.post(
                    "/api/ai/explain",
                    json={"category": "procurement", "facility_id": "FAC001", "medicine_id": "MED001"},
                    headers=hdrs,
                )
                self.assertEqual(ok.status_code, 200, msg=ok.text)

                bad_cat = self.client.post(
                    "/api/ai/explain",
                    json={"category": "unknown", "facility_id": "FAC001"},
                    headers=hdrs,
                )
                self.assertEqual(bad_cat.status_code, 400)

            # Other roles preserve existing permissions
            admin_hdrs = self._headers("norm-admin")
            for cat_payload in (
                {"category": "stockout", "facility_id": "FAC001", "medicine_id": "MED001"},
                {"category": "expiry", "facility_id": "FAC001", "medicine_id": "MED001"},
                {"category": "transfer", "proposal_id": "PROP-001"},
                {"category": "procurement", "facility_id": "FAC001", "medicine_id": "MED001"},
            ):
                self.assertEqual(
                    self.client.post("/api/ai/explain", json=cat_payload, headers=admin_hdrs).status_code,
                    200,
                )

    # --------------------------------------------------------
    # PRIORITY 2: FORECAST MODEL COMPARISON FACILITY ISOLATION
    # --------------------------------------------------------

    def test_priority2_forecast_model_comparison_facility_isolation(self):
        # Normal and demo FACILITY_PHARMACIST (FAC003) must only receive FAC003 metrics
        for hdrs in (self._headers("norm-fac"), self._demo_headers("FACILITY_PHARMACIST")):
            resp = self.client.get("/api/forecasts/models/comparison", headers=hdrs)
            self.assertEqual(resp.status_code, 200)
            rows = resp.json()["model_comparison"]
            self.assertTrue(rows)
            facilities = {row["facility_id"] for row in rows}
            self.assertEqual(facilities, {"FAC003"})
            self.assertEqual(resp.json()["total_models"], len(rows))

        # Unassigned facility pharmacist rejected with 403
        unassigned_resp = self.client.get(
            "/api/forecasts/models/comparison",
            headers=self._headers("norm-fac-unassigned"),
        )
        self.assertEqual(unassigned_resp.status_code, 403)

        # District-level roles and Procurement Officer still receive all district facilities
        for hdrs in (
            self._headers("norm-admin"),
            self._demo_headers("DISTRICT_ADMIN"),
            self._demo_headers("DISTRICT_PHARMACIST"),
            self._demo_headers("PROCUREMENT_OFFICER"),
        ):
            resp = self.client.get("/api/forecasts/models/comparison", headers=hdrs)
            self.assertEqual(resp.status_code, 200)
            facilities = {row["facility_id"] for row in resp.json()["model_comparison"]}
            self.assertGreater(len(facilities), 1)
            self.assertIn("FAC001", facilities)
            self.assertIn("FAC003", facilities)

    # --------------------------------------------------------
    # PRIORITY 3: RATE LIMIT HARDENING & PROXY IP HANDLING
    # --------------------------------------------------------

    @patch.dict(
        os.environ,
        {
            "DEMO_LOGIN_RATE_LIMIT_MAX_REQUESTS": "2",
            "DEMO_LOGIN_RATE_LIMIT_WINDOW_SECONDS": "60",
            "TRUSTED_PROXY_COUNT": "0",
        },
        clear=False,
    )
    def test_priority3_spoofed_xff_ignored_when_untrusted_and_rightmost_used_for_trusted_proxy(self):
        # Spoofed X-Forwarded-For values cannot bypass rate limiting when TRUSTED_PROXY_COUNT=0
        for idx in range(2):
            r = self.client.post(
                "/api/auth/demo-login",
                json={"role": "DISTRICT_ADMIN"},
                headers={"X-Forwarded-For": f"10.0.0.{idx + 1}"},
            )
            self.assertEqual(r.status_code, 200)

        blocked = self.client.post(
            "/api/auth/demo-login",
            json={"role": "DISTRICT_ADMIN"},
            headers={"X-Forwarded-For": "10.0.0.99"},
        )
        self.assertEqual(blocked.status_code, 429)

        # With TRUSTED_PROXY_COUNT=1, client-injected leftmost IP is ignored and rightmost proxy-appended IP governs
        auth_api.clear_demo_login_rate_limit()
        with patch.dict(os.environ, {"TRUSTED_PROXY_COUNT": "1"}, clear=False):
            for idx in range(2):
                r = self.client.post(
                    "/api/auth/demo-login",
                    json={"role": "DISTRICT_ADMIN"},
                    headers={"X-Forwarded-For": f"198.51.100.{idx + 10}, 203.0.113.5"},
                )
                self.assertEqual(r.status_code, 200)

            blocked_proxy = self.client.post(
                "/api/auth/demo-login",
                json={"role": "DISTRICT_ADMIN"},
                headers={"X-Forwarded-For": "198.51.100.250, 203.0.113.5"},
            )
            self.assertEqual(blocked_proxy.status_code, 429)

    def test_priority3_bounded_rate_limiter_eviction_and_ai_chatbot_limits(self):
        limiter = SlidingWindowRateLimiter(max_keys=16)
        for i in range(40):
            limiter.enforce(((f"k:{i}", 5),), window_seconds=60, detail="limit")
        self.assertLessEqual(len(limiter._buckets), 16)

        with patch.dict(
            os.environ,
            {
                "AI_RATE_LIMIT_MAX_REQUESTS": "2",
                "AI_RATE_LIMIT_WINDOW_SECONDS": "60",
                "CHATBOT_RATE_LIMIT_MAX_REQUESTS": "2",
                "CHATBOT_RATE_LIMIT_WINDOW_SECONDS": "60",
            },
            clear=False,
        ):
            hdrs = self._demo_headers("DISTRICT_ADMIN")
            with patch("app.api.ai.generate_ai_explanation", return_value="OK"):
                for _ in range(2):
                    self.assertEqual(
                        self.client.post(
                            "/api/ai/explain",
                            json={"category": "procurement", "facility_id": "FAC001", "medicine_id": "MED001"},
                            headers=hdrs,
                        ).status_code,
                        200,
                    )
                ai_limited = self.client.post(
                    "/api/ai/explain",
                    json={"category": "procurement", "facility_id": "FAC001", "medicine_id": "MED001"},
                    headers=hdrs,
                )
                self.assertEqual(ai_limited.status_code, 429)
                self.assertIn("retry-after", ai_limited.headers)

            with patch("app.api.chatbot.generate_ai_explanation", return_value="OK"):
                for _ in range(2):
                    self.assertEqual(
                        self.client.post(
                            "/api/chatbot/ask",
                            json={"question": "Give me a district summary"},
                            headers=hdrs,
                        ).status_code,
                        200,
                    )
                chat_limited = self.client.post(
                    "/api/chatbot/ask",
                    json={"question": "Give me a district summary"},
                    headers=hdrs,
                )
                self.assertEqual(chat_limited.status_code, 429)
                self.assertIn("retry-after", chat_limited.headers)

    # --------------------------------------------------------
    # PRIORITY 4: CONCURRENT DEMO PROVISIONING RACE CONDITION
    # --------------------------------------------------------

    def test_priority4_concurrent_demo_provisioning_handles_integrity_error(self):
        db = self.SessionLocal()
        demo_email = get_demo_email_for_role("DISTRICT_PHARMACIST")
        secret, _ = resolve_demo_credential("DISTRICT_PHARMACIST", JWT_SECRET_KEY)

        orig_commit = db.commit
        call_count = 0

        def simulated_concurrent_commit():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # Simulate another worker inserting the same demo account before our commit
                other_session = self.SessionLocal()
                other_session.add(
                    User(
                        id="concurrent-demo-dpharm",
                        email=demo_email,
                        full_name="Demo District Pharmacist",
                        password_hash=hash_password(secret),
                        role="DISTRICT_PHARMACIST",
                        facility_id=None,
                        is_active=True,
                    )
                )
                other_session.commit()
                other_session.close()
                raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed: users.email"))
            return orig_commit()

        with patch.object(db, "commit", side_effect=simulated_concurrent_commit):
            user = authenticate_demo_role(
                db,
                "DISTRICT_PHARMACIST",
                jwt_secret_key=JWT_SECRET_KEY,
                hash_password_fn=hash_password,
                verify_password_fn=verify_password,
            )

        self.assertEqual(user.id, "concurrent-demo-dpharm")
        self.assertEqual(user.email, demo_email)
        self.assertEqual(db.query(User).filter(User.email == demo_email).count(), 1)
        db.close()

    # --------------------------------------------------------
    # PRIORITY 5: UNUSED REFERENCE ROUTER HARDENED
    # --------------------------------------------------------

    def test_priority5_reference_router_requires_auth_and_scopes_facility(self):
        test_ref_app = FastAPI()
        test_ref_app.include_router(reference_api.router)

        def override_get_db():
            session = self.SessionLocal()
            try:
                yield session
            finally:
                session.close()

        test_ref_app.dependency_overrides[get_db] = override_get_db
        ref_client = TestClient(test_ref_app)

        self.assertIn(ref_client.get("/api/facilities").status_code, (401, 403))
        self.assertIn(ref_client.get("/api/medicines").status_code, (401, 403))

        fac_resp = ref_client.get("/api/facilities", headers=self._headers("norm-fac"))
        self.assertEqual(fac_resp.status_code, 200)
        self.assertEqual([f["id"] for f in fac_resp.json()["facilities"]], ["FAC003"])


if __name__ == "__main__":
    unittest.main()
