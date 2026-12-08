import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import auth as auth_api
from app.database import get_db
from app.main import app
from app.models.models import Facility, InventoryBatch, Medicine, User
from app.services.security import ACCESS_TOKEN_EXPIRE_MINUTES, hash_password


class TestSecurityPhase1(unittest.TestCase):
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
        Facility.__table__.create(bind=cls.engine)
        Medicine.__table__.create(bind=cls.engine)
        InventoryBatch.__table__.create(bind=cls.engine)
        User.__table__.create(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        User.__table__.drop(bind=cls.engine)
        InventoryBatch.__table__.drop(bind=cls.engine)
        Medicine.__table__.drop(bind=cls.engine)
        Facility.__table__.drop(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        auth_api.clear_login_rate_limit()
        db = self.SessionLocal()
        db.query(InventoryBatch).delete()
        db.query(User).delete()
        db.query(Medicine).delete()
        db.query(Facility).delete()

        db.add_all(
            [
                Facility(id="FAC001", name="District Hospital", type="District Hospital", area="Vijayawada", is_warehouse=False),
                Facility(id="FAC003", name="Patamata UHC", type="Urban Health Centre", area="Patamata", is_warehouse=False),
            ]
        )
        db.add(Medicine(id="MED001", name="Paracetamol 500mg", category="Analgesic", unit="Tablet", lead_time_days=7))
        db.add_all(
            [
                InventoryBatch(
                    batch_id="B-FAC001",
                    facility_id="FAC001",
                    medicine_id="MED001",
                    quantity=100,
                    expiry_date=date.today() + timedelta(days=90),
                    received_date=date.today() - timedelta(days=10),
                ),
                InventoryBatch(
                    batch_id="B-FAC003",
                    facility_id="FAC003",
                    medicine_id="MED001",
                    quantity=40,
                    expiry_date=date.today() + timedelta(days=60),
                    received_date=date.today() - timedelta(days=5),
                ),
            ]
        )
        pw_hash = hash_password("StrongPass#1234")
        db.add_all(
            [
                User(
                    id="u-admin",
                    email="admin@mediraksha.local",
                    full_name="Admin User",
                    password_hash=pw_hash,
                    role="DISTRICT_ADMIN",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-fac",
                    email="fac@mediraksha.local",
                    full_name="Facility User",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id="FAC003",
                    is_active=True,
                ),
                User(
                    id="u-fac-unassigned",
                    email="unassigned@mediraksha.local",
                    full_name="Unassigned Facility User",
                    password_hash=pw_hash,
                    role="FACILITY_PHARMACIST",
                    facility_id=None,
                    is_active=True,
                ),
                User(
                    id="u-unknown-role",
                    email="unknown@mediraksha.local",
                    full_name="Unknown Role",
                    password_hash=pw_hash,
                    role="GUEST",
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

    def _login_token(self, email: str) -> dict:
        resp = self.client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPass#1234"},
        )
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def test_inventory_rbac_and_unassigned_facility_rejection(self):
        unauth = self.client.get("/api/inventory/")
        self.assertIn(unauth.status_code, (401, 403))

        guest_login = self._login_token("unknown@mediraksha.local")
        guest_resp = self.client.get(
            "/api/inventory/",
            headers={"Authorization": f"Bearer {guest_login['access_token']}"},
        )
        self.assertEqual(guest_resp.status_code, 403)

        unassigned_login = self._login_token("unassigned@mediraksha.local")
        unassigned_resp = self.client.get(
            "/api/inventory/",
            headers={"Authorization": f"Bearer {unassigned_login['access_token']}"},
        )
        self.assertEqual(unassigned_resp.status_code, 403)

        fac_login = self._login_token("fac@mediraksha.local")
        fac_resp = self.client.get(
            "/api/inventory/",
            headers={"Authorization": f"Bearer {fac_login['access_token']}"},
        )
        self.assertEqual(fac_resp.status_code, 200)
        fac_rows = fac_resp.json()["data"]
        self.assertEqual(len(fac_rows), 1)
        self.assertEqual(fac_rows[0]["facility_id"], "FAC003")

        admin_login = self._login_token("admin@mediraksha.local")
        admin_resp = self.client.get(
            "/api/inventory/",
            headers={"Authorization": f"Bearer {admin_login['access_token']}"},
        )
        self.assertEqual(admin_resp.status_code, 200)
        self.assertEqual(admin_resp.json()["total_records"], 2)

    @patch.dict(
        os.environ,
        {
            "LOGIN_RATE_LIMIT_MAX_REQUESTS": "3",
            "LOGIN_RATE_LIMIT_WINDOW_SECONDS": "60",
        },
        clear=False,
    )
    def test_login_brute_force_rate_limit_and_expiration_metadata(self):
        for _ in range(3):
            bad = self.client.post(
                "/api/auth/login",
                json={"email": "admin@mediraksha.local", "password": "WrongPassword#1"},
            )
            self.assertEqual(bad.status_code, 401)

        blocked = self.client.post(
            "/api/auth/login",
            json={"email": "admin@mediraksha.local", "password": "StrongPass#1234"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("retry-after", blocked.headers)

        auth_api.clear_login_rate_limit()
        ok = self._login_token("admin@mediraksha.local")
        self.assertEqual(ok["expires_in_minutes"], ACCESS_TOKEN_EXPIRE_MINUTES)

    def test_security_headers_and_auth_cache_control(self):
        root_resp = self.client.get("/", headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(root_resp.headers.get("x-frame-options"), "DENY")
        self.assertEqual(
            root_resp.headers.get("referrer-policy"),
            "strict-origin-when-cross-origin",
        )
        self.assertIn("geolocation=()", root_resp.headers.get("permissions-policy", ""))
        self.assertIn("max-age=31536000", root_resp.headers.get("strict-transport-security", ""))

        login_resp = self.client.post(
            "/api/auth/login",
            json={"email": "admin@mediraksha.local", "password": "StrongPass#1234"},
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp.headers.get("cache-control"), "no-store")


if __name__ == "__main__":
    unittest.main()
