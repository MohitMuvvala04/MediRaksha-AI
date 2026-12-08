import time
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dashboard import dashboard_summary
from app.api.notifications import notification_summary
from app.models.models import (
    Base,
    ConsumptionHistory,
    ExpiryIntelligence,
    Facility,
    InventoryBatch,
    Medicine,
    Notification,
    ProcurementRecommendation,
    StockoutPrediction,
    TransferProposal,
)
from app.services.inventory_refresh import (
    calculate_daily_demand,
    get_available_stock,
    refresh_inventory_intelligence,
)


def _user(role: str, facility_id: str | None = None):
    return SimpleNamespace(
        id=f"test-{role.lower()}",
        role=role,
        facility_id=facility_id,
        is_active=True,
    )


class TestPerformancePhase2(unittest.TestCase):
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
        cls.executed_queries: list[str] = []

        @event.listens_for(cls.engine, "before_cursor_execute")
        def _count_query(conn, cursor, statement, parameters, context, executemany):
            cls.executed_queries.append(statement)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        db = self.SessionLocal()
        for model in (
            Notification,
            ProcurementRecommendation,
            ExpiryIntelligence,
            StockoutPrediction,
            TransferProposal,
            InventoryBatch,
            ConsumptionHistory,
            Medicine,
            Facility,
        ):
            db.query(model).delete()

        today = date.today()

        # Seed 8 facilities x 10 medicines = 80 facility-medicine pairs
        for f_idx in range(1, 9):
            fid = f"FAC{f_idx:03d}"
            db.add(
                Facility(
                    id=fid,
                    name=f"Facility {f_idx}",
                    type="District Warehouse" if f_idx == 2 else "Health Centre",
                    area="Vijayawada",
                    is_warehouse=(f_idx == 2),
                )
            )
        for m_idx in range(1, 11):
            mid = f"MED{m_idx:03d}"
            db.add(
                Medicine(
                    id=mid,
                    name=f"Medicine {m_idx}",
                    category="Essential",
                    unit="Tablet",
                    lead_time_days=5 + (m_idx % 5),
                )
            )

        # Populate varied consumption & multi-batch inventory across all 80 pairs
        for f_idx in range(1, 9):
            fid = f"FAC{f_idx:03d}"
            for m_idx in range(1, 11):
                mid = f"MED{m_idx:03d}"
                if m_idx < 10:
                    db.add(
                        ConsumptionHistory(
                            date=today - timedelta(days=5),
                            facility_id=fid,
                            medicine_id=mid,
                            consumed_quantity=float((f_idx + m_idx) * 14),
                        )
                    )
                db.add(
                    InventoryBatch(
                        batch_id=f"B-{fid}-{mid}-1",
                        facility_id=fid,
                        medicine_id=mid,
                        quantity=float((f_idx * 10) + (m_idx * 3)),
                        expiry_date=today + timedelta(days=12 + (m_idx * 4)),
                        received_date=today - timedelta(days=20),
                    )
                )
                if m_idx % 2 == 0:
                    db.add(
                        InventoryBatch(
                            batch_id=f"B-{fid}-{mid}-2",
                            facility_id=fid,
                            medicine_id=mid,
                            quantity=25.0,
                            expiry_date=today + timedelta(days=45),
                            received_date=today - timedelta(days=10),
                        )
                    )

        db.add_all(
            [
                TransferProposal(
                    proposal_id="PROP-001",
                    donor_facility_id="FAC002",
                    recipient_facility_id="FAC001",
                    medicine_id="MED001",
                    batch_id="B-FAC002-MED001-1",
                    proposed_quantity=15.0,
                    status="APPROVED",
                    generated_date=today,
                ),
                TransferProposal(
                    proposal_id="PROP-002",
                    donor_facility_id="FAC002",
                    recipient_facility_id="FAC003",
                    medicine_id="MED002",
                    batch_id="B-FAC002-MED002-1",
                    proposed_quantity=10.0,
                    status="PENDING_APPROVAL",
                    generated_date=today,
                ),
            ]
        )

        db.add_all(
            [
                Notification(
                    facility_id="FAC003",
                    medicine_id="MED001",
                    title="Critical Stockout: Medicine 1",
                    message="Alert 1",
                    severity="CRITICAL",
                    is_read=False,
                ),
                Notification(
                    facility_id="FAC003",
                    medicine_id="MED002",
                    title="Expiry Risk Alert: Medicine 2",
                    message="Alert 2",
                    severity="WARNING",
                    is_read=False,
                ),
                Notification(
                    facility_id="FAC001",
                    medicine_id="MED003",
                    title="Procurement Required: Medicine 3",
                    message="Alert 3",
                    severity="INFO",
                    is_read=False,
                ),
                Notification(
                    facility_id="FAC001",
                    medicine_id="MED004",
                    title="Medicine Transfer Approved",
                    message="Alert 4",
                    severity="INFO",
                    is_read=True,
                ),
            ]
        )

        db.commit()
        db.close()

    def test_inventory_refresh_query_count_and_calculation_equivalence(self):
        db = self.SessionLocal()
        try:
            self.executed_queries.clear()
            t0 = time.perf_counter()
            summary = refresh_inventory_intelligence(db)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            db.commit()

            query_count = len(self.executed_queries)
            # 8 facilities x 10 medicines = 80 pairs (~400+ queries before; <= 16 statements now)
            self.assertLessEqual(query_count, 16)
            self.assertLess(elapsed_ms, 2000)

            self.assertEqual(summary["updated"]["stockout_predictions"], 80)
            self.assertEqual(summary["updated"]["procurement_recommendations"], 80)
            self.assertGreater(summary["updated"]["expiry_intelligence"], 80)

            today = date.today()
            stockout_rows = db.query(StockoutPrediction).all()
            for row in stockout_rows:
                expected_demand = round(
                    calculate_daily_demand(db, row.facility_id, row.medicine_id, today),
                    2,
                )
                expected_stock = round(
                    get_available_stock(db, row.facility_id, row.medicine_id, today),
                    2,
                )
                self.assertEqual(row.average_daily_demand, expected_demand)
                self.assertEqual(row.available_stock, expected_stock)

            proc_row = (
                db.query(ProcurementRecommendation)
                .filter(
                    ProcurementRecommendation.facility_id == "FAC001",
                    ProcurementRecommendation.medicine_id == "MED001",
                )
                .first()
            )
            self.assertIsNotNone(proc_row)
            self.assertEqual(proc_row.approved_incoming_transfers, 15.0)
        finally:
            db.close()

    def test_dashboard_summary_query_reduction_and_parity(self):
        db = self.SessionLocal()
        try:
            refresh_inventory_intelligence(db)
            db.commit()

            # Admin summary (reduced from 15 queries to 7)
            self.executed_queries.clear()
            admin_data = dashboard_summary(db=db, current_user=_user("DISTRICT_ADMIN"))
            admin_queries = len(self.executed_queries)
            self.assertLessEqual(admin_queries, 7)

            self.assertEqual(admin_data["overview"]["total_facilities"], 8)
            self.assertEqual(admin_data["overview"]["total_medicines"], 10)
            self.assertEqual(admin_data["stockout_intelligence"]["total_records"], 80)
            self.assertEqual(admin_data["redistribution"]["pending_proposals"], 1)
            self.assertEqual(admin_data["redistribution"]["approved_proposals"], 1)

            # Facility pharmacist scoping (also <= 7 queries)
            self.executed_queries.clear()
            fac_data = dashboard_summary(
                db=db,
                current_user=_user("FACILITY_PHARMACIST", "FAC003"),
            )
            self.assertLessEqual(len(self.executed_queries), 7)
            self.assertEqual(fac_data["overview"]["total_facilities"], 1)
            self.assertEqual(fac_data["stockout_intelligence"]["total_records"], 10)
            self.assertEqual(fac_data["redistribution"]["pending_proposals"], 1)

            # Procurement officer summary (reduced from 2 queries to 1)
            self.executed_queries.clear()
            proc_data = dashboard_summary(
                db=db,
                current_user=_user("PROCUREMENT_OFFICER"),
            )
            self.assertEqual(len(self.executed_queries), 1)
            self.assertIn("total_recommended_order_quantity", proc_data["procurement"])
            self.assertGreaterEqual(proc_data["procurement"]["medicines_requiring_reorder"], 0)
        finally:
            db.close()

    def test_notification_summary_single_query_and_role_counts(self):
        db = self.SessionLocal()
        try:
            self.executed_queries.clear()
            admin_summary = notification_summary(
                db=db,
                current_user=_user("DISTRICT_ADMIN"),
            )
            self.assertEqual(len(self.executed_queries), 1)
            self.assertEqual(admin_summary["total_notifications"], 4)
            self.assertEqual(admin_summary["unread_notifications"], 3)
            self.assertEqual(admin_summary["critical_unread"], 1)
            self.assertEqual(admin_summary["warning_unread"], 1)
            self.assertEqual(admin_summary["info_unread"], 1)

            self.executed_queries.clear()
            fac_summary = notification_summary(
                db=db,
                current_user=_user("FACILITY_PHARMACIST", "FAC003"),
            )
            self.assertEqual(len(self.executed_queries), 1)
            self.assertEqual(fac_summary["total_notifications"], 2)
            self.assertEqual(fac_summary["unread_notifications"], 2)
            self.assertEqual(fac_summary["critical_unread"], 1)
            self.assertEqual(fac_summary["warning_unread"], 1)
            self.assertEqual(fac_summary["info_unread"], 0)

            self.executed_queries.clear()
            proc_summary = notification_summary(
                db=db,
                current_user=_user("PROCUREMENT_OFFICER"),
            )
            self.assertEqual(len(self.executed_queries), 1)
            self.assertEqual(proc_summary["total_notifications"], 1)
            self.assertEqual(proc_summary["unread_notifications"], 1)
            self.assertEqual(proc_summary["info_unread"], 1)
        finally:
            db.close()

    def test_database_indexes_defined_for_hot_tables(self):
        inspector = inspect(self.engine)
        expected_indexed_tables = {
            "consumption_history": "ix_consumption_history_fac_med_date",
            "inventory_batches": "ix_inventory_batches_fac_med_exp",
            "stockout_predictions": "ix_stockout_predictions_fac_med",
            "expiry_intelligence": "ix_expiry_intelligence_fac_risk",
            "transfer_proposals": "ix_transfer_proposals_status_date",
            "procurement_recommendations": "ix_procurement_fac_med",
            "demand_forecasts": "ix_demand_forecasts_fac_med_date",
            "notifications": "ix_notifications_fac_read_created",
        }
        for table_name, expected_idx in expected_indexed_tables.items():
            idx_names = {idx["name"] for idx in inspector.get_indexes(table_name)}
            self.assertIn(expected_idx, idx_names, f"Missing index {expected_idx} on {table_name}")


if __name__ == "__main__":
    unittest.main()
