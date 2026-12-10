import unittest
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models.order import Order, OrderSize, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.routers import admin_panel
from app.schemas.admin_panel import PanelCourierCreate
from app.services.admin_panel_service import AdminPanelService


class TestAdminPanelCouriersAndStats(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Store(id=1, name="A", address="A", city="Lviv", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
            Store(id=2, name="B", address="B", city="Lviv", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
        ])
        self.admin = User(full_name="Admin", role=UserRole.ADMIN, status=UserStatus.ACTIVE)
        self.seller = User(full_name="Seller", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=1)
        self.c1 = User(full_name="Андрій", role=UserRole.COURIER, status=UserStatus.ACTIVE, telegram_id=11)
        self.c2 = User(full_name="Богдан", role=UserRole.COURIER, status=UserStatus.ACTIVE, telegram_id=12)
        self.db.add_all([self.admin, self.seller, self.c1, self.c2])
        self.db.commit()
        self.n = 0

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _order(self, courier, status, size, delivered_at):
        self.n += 1
        self.db.add(Order(
            number=f"2026-{self.n:06d}", from_store_id=1, to_store_id=2, created_by=self.seller.id,
            courier_id=courier.id, description="x", size=size, status=status,
            created_at=delivered_at, delivered_at=delivered_at,
        ))
        self.db.commit()

    def test_create_and_manage_courier(self):
        created = admin_panel.panel_create_courier(PanelCourierCreate(full_name="Новий Кур'єр"), self.admin, self.db)
        self.assertTrue(created["activation_code"])
        self.assertFalse(created["telegram_linked"])
        cid = created["id"]
        self.assertEqual(admin_panel.panel_deactivate_courier(cid, self.admin, self.db)["status"], UserStatus.INACTIVE)
        self.assertEqual(admin_panel.panel_activate_courier(cid, self.admin, self.db)["status"], UserStatus.ACTIVE)
        reset = admin_panel.panel_reset_courier_telegram(self.c1.id, self.admin, self.db)
        self.assertFalse(reset["telegram_linked"])
        self.assertTrue(reset["activation_code"])
        with self.assertRaises(HTTPException) as ctx:
            admin_panel.panel_courier_detail(self.seller.id, self.admin, self.db)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_stats_count_completed_orders_by_size_and_period(self):
        now = datetime(2026, 12, 10, 18, 0)  # 20:00 in Kyiv
        today = datetime(2026, 12, 10, 9, 0)
        earlier_this_month = datetime(2026, 12, 2, 9, 0)
        last_month = datetime(2026, 11, 20, 9, 0)
        self._order(self.c1, OrderStatus.COMPLETED, OrderSize.SMALL, today)
        self._order(self.c1, OrderStatus.COMPLETED, OrderSize.LARGE, today)
        self._order(self.c1, OrderStatus.DELIVERED, OrderSize.MEDIUM, earlier_this_month)
        self._order(self.c2, OrderStatus.COMPLETED, None, last_month)
        self._order(self.c2, OrderStatus.ACCEPTED, OrderSize.SMALL, today)  # not finished

        stats_today = AdminPanelService.courier_stats(self.db, "today", now)
        self.assertEqual(stats_today["totals"], {"total": 2, "SMALL": 1, "MEDIUM": 0, "LARGE": 1, "NONE": 0})
        self.assertEqual(stats_today["couriers"][0]["full_name"], "Андрій")
        self.assertEqual(stats_today["couriers"][1]["total"], 0)

        month = AdminPanelService.courier_stats(self.db, "month", now)
        self.assertEqual(month["totals"]["total"], 3)
        self.assertEqual(month["totals"]["MEDIUM"], 1)

        everything = AdminPanelService.courier_stats(self.db, "all", now)
        self.assertEqual(everything["totals"]["total"], 4)
        self.assertEqual(everything["totals"]["NONE"], 1)

        with self.assertRaises(HTTPException):
            admin_panel.panel_stats("year", self.admin, self.db)

    def test_today_starts_at_kyiv_midnight(self):
        now = datetime(2026, 12, 10, 18, 0)
        # 22:30 UTC on Dec 9 == 00:30 on Dec 10 in Kyiv -> counts as today
        self._order(self.c1, OrderStatus.COMPLETED, OrderSize.SMALL, datetime(2026, 12, 9, 22, 30))
        # 21:30 UTC on Dec 9 == 23:30 on Dec 9 in Kyiv -> yesterday
        self._order(self.c1, OrderStatus.COMPLETED, OrderSize.SMALL, datetime(2026, 12, 9, 21, 30))
        self.assertEqual(AdminPanelService.courier_stats(self.db, "today", now)["totals"]["total"], 1)


if __name__ == "__main__":
    unittest.main()
