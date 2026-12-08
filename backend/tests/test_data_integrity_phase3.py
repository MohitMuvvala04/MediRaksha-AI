import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.approvals import MAX_BATCH_ID_LENGTH, build_recipient_batch_id
from app.database import get_db
from app.main import app
from app.models.models import (
    Base,
    ConsumptionHistory,
    Facility,
    InventoryBatch,
    Medicine,
    TransferProposal,
    User,
)
from app.services.inventory_refresh import get_available_stock
from app.services.security import get_current_user


def _admin_user():
    return User(
        id="u-admin-phase3",
        email="admin@mediraksha.local",
        full_name="District Admin",
        password_hash="unused",
        role="DISTRICT_ADMIN",
        facility_id=None,
        is_active=True,
    )


class TestDataIntegrityPhase3(unittest.TestCase):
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
        db = self.SessionLocal()
        for model in (
            TransferProposal,
            InventoryBatch,
            ConsumptionHistory,
            Medicine,
            Facility,
        ):
            db.query(model).delete()

        today = date.today()
        # Note: FAC-DEPOT has is_warehouse=True WITHOUT 'warehouse' in type string;
        # FAC-ANNEX has 'warehouse' in type string WITHOUT is_warehouse=True.
        db.add_all(
            [
                Facility(
                    id="FAC-DEPOT",
                    name="Central Regional Depot",
                    type="Regional Supply Hub",
                    area="Vijayawada",
                    is_warehouse=True,
                ),
                Facility(
                    id="FAC-ANNEX",
                    name="Hospital Annex",
                    type="Clinic Warehouse Store",
                    area="Patamata",
                    is_warehouse=False,
                ),
                Facility(
                    id="FAC-RECIP",
                    name="Primary Health Centre",
                    type="Primary Health Centre",
                    area="Ibrahimpatnam",
                    is_warehouse=False,
                ),
            ]
        )
        db.add(
            Medicine(
                id="MED001",
                name="Amoxicillin 500mg",
                category="Antibiotic",
                unit="Capsule",
                lead_time_days=5,
            )
        )
        db.add(
            ConsumptionHistory(
                date=today - timedelta(days=1),
                facility_id="FAC-RECIP",
                medicine_id="MED001",
                consumed_quantity=28.0,
            )
        )
        db.add_all(
            [
                InventoryBatch(
                    batch_id="B-EXP-YESTERDAY",
                    facility_id="FAC-ANNEX",
                    medicine_id="MED001",
                    quantity=50.0,
                    expiry_date=today - timedelta(days=1),
                    received_date=today - timedelta(days=30),
                ),
                InventoryBatch(
                    batch_id="B-EXP-TODAY",
                    facility_id="FAC-ANNEX",
                    medicine_id="MED001",
                    quantity=40.0,
                    expiry_date=today,
                    received_date=today - timedelta(days=20),
                ),
                InventoryBatch(
                    batch_id="B-DEPOT-1",
                    facility_id="FAC-DEPOT",
                    medicine_id="MED001",
                    quantity=100.0,
                    expiry_date=today + timedelta(days=60),
                    received_date=today - timedelta(days=10),
                ),
            ]
        )
        db.add_all(
            [
                TransferProposal(
                    proposal_id="PROP-EXPIRED",
                    donor_facility_id="FAC-ANNEX",
                    recipient_facility_id="FAC-RECIP",
                    medicine_id="MED001",
                    medicine_name="Amoxicillin 500mg",
                    batch_id="B-EXP-YESTERDAY",
                    proposed_quantity=10.0,
                    status="PENDING_APPROVAL",
                    generated_date=today,
                ),
                TransferProposal(
                    proposal_id="PROP-TODAY",
                    donor_facility_id="FAC-ANNEX",
                    recipient_facility_id="FAC-RECIP",
                    medicine_id="MED001",
                    medicine_name="Amoxicillin 500mg",
                    batch_id="B-EXP-TODAY",
                    proposed_quantity=35.0,
                    status="PENDING_APPROVAL",
                    generated_date=today,
                ),
                TransferProposal(
                    proposal_id="PROP-DEPOT-OVER-RESERVE",
                    donor_facility_id="FAC-DEPOT",
                    recipient_facility_id="FAC-RECIP",
                    medicine_id="MED001",
                    medicine_name="Amoxicillin 500mg",
                    batch_id="B-DEPOT-1",
                    proposed_quantity=80.0,  # leaves 20 < 30% reserve
                    status="PENDING_APPROVAL",
                    generated_date=today,
                ),
                TransferProposal(
                    proposal_id="PROP-DEPOT-SAFE",
                    donor_facility_id="FAC-DEPOT",
                    recipient_facility_id="FAC-RECIP",
                    medicine_id="MED001",
                    medicine_name="Amoxicillin 500mg",
                    batch_id="B-DEPOT-1",
                    proposed_quantity=60.0,  # leaves 40 >= 30% reserve
                    status="PENDING_APPROVAL",
                    generated_date=today,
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
        app.dependency_overrides[get_current_user] = _admin_user
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_expiry_boundary_consistent_for_today_and_yesterday(self):
        db = self.SessionLocal()
        try:
            # Batch expiring today (40 units) IS counted; yesterday (50 units) is excluded.
            self.assertEqual(
                get_available_stock(db, "FAC-ANNEX", "MED001", date.today()),
                40.0,
            )
        finally:
            db.close()

        # Expired batch (< today) must be rejected
        expired_resp = self.client.post(
            "/api/approvals/PROP-EXPIRED/approve",
            json={"comments": "Attempt expired transfer"},
        )
        self.assertEqual(expired_resp.status_code, 400)

        # Batch expiring today (== today) is treated consistently as active today,
        # and FAC-ANNEX has is_warehouse=False so transferring 35/40 succeeds despite 'Warehouse' in type string.
        today_resp = self.client.post(
            "/api/approvals/PROP-TODAY/approve",
            json={"comments": "Transfer batch valid today"},
        )
        self.assertEqual(today_resp.status_code, 200)
        self.assertEqual(today_resp.json()["donor_remaining_stock"], 5.0)

    def test_warehouse_reserve_enforced_via_is_warehouse_boolean(self):
        over_reserve = self.client.post(
            "/api/approvals/PROP-DEPOT-OVER-RESERVE/approve",
            json={"comments": "Exceeds 30 percent depot reserve"},
        )
        self.assertEqual(over_reserve.status_code, 409)
        self.assertIn("protected reserve", over_reserve.json()["detail"])

        safe_resp = self.client.post(
            "/api/approvals/PROP-DEPOT-SAFE/approve",
            json={"comments": "Leaves 40 percent at warehouse"},
        )
        self.assertEqual(safe_resp.status_code, 200)
        self.assertEqual(safe_resp.json()["donor_remaining_stock"], 40.0)

    def test_recipient_batch_id_respects_varchar_100_limit_and_persists(self):
        short_id = build_recipient_batch_id("B001", "P001")
        self.assertEqual(short_id, "B001-TR-P001")

        long_batch = "B-" + ("X" * 70)
        long_prop = "PROP-" + ("Y" * 60)
        bounded_id = build_recipient_batch_id(long_batch, long_prop)
        self.assertLessEqual(len(bounded_id), MAX_BATCH_ID_LENGTH)
        self.assertEqual(bounded_id, build_recipient_batch_id(long_batch, long_prop))

        db = self.SessionLocal()
        try:
            today = date.today()
            db.add(
                InventoryBatch(
                    batch_id=long_batch,
                    facility_id="FAC-ANNEX",
                    medicine_id="MED001",
                    quantity=25.0,
                    expiry_date=today + timedelta(days=30),
                    received_date=today,
                )
            )
            db.add(
                TransferProposal(
                    proposal_id=long_prop,
                    donor_facility_id="FAC-ANNEX",
                    recipient_facility_id="FAC-RECIP",
                    medicine_id="MED001",
                    medicine_name="Amoxicillin 500mg",
                    batch_id=long_batch,
                    proposed_quantity=10.0,
                    status="PENDING_APPROVAL",
                    generated_date=today,
                )
            )
            db.commit()
        finally:
            db.close()

        resp = self.client.post(
            f"/api/approvals/{long_prop}/approve",
            json={"comments": "Long batch ID transfer"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertLessEqual(
            len(resp.json()["recipient_batch_id"]),
            MAX_BATCH_ID_LENGTH,
        )


if __name__ == "__main__":
    unittest.main()
