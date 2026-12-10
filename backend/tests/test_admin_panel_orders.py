import unittest
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models.order import Order, OrderPriority, OrderSize, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.routers import admin_panel
from app.services.admin_panel_service import AdminPanelService

NOW = datetime(2026, 12, 10, 18, 0)


class TestAdminPanelOrders(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Store(id=1, name="Форум", address="A", city="Lviv", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
            Store(id=2, name="Франка", address="B", city="Lviv", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
        ])
        self.admin = User(full_name="Admin", role=UserRole.ADMIN, status=UserStatus.ACTIVE)
        self.seller = User(full_name="Продавець", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=1)
        self.courier = User(full_name="Кур'єр", role=UserRole.COURIER, status=UserStatus.ACTIVE)
        self.db.add_all([self.admin, self.seller, self.courier])
        self.db.commit()
        self.n = 0

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _order(self, status, created_minutes_ago=5, priority=OrderPriority.NORMAL, courier=None, accepted_minutes_ago=None):
        self.n += 1
        order = Order(
            number=f"2026-{self.n:06d}", from_store_id=1, to_store_id=2, created_by=self.seller.id,
            courier_id=courier.id if courier else None, description="iPhone", size=OrderSize.LARGE,
            priority=priority, status=status, created_at=NOW - timedelta(minutes=created_minutes_ago),
            accepted_at=NOW - timedelta(minutes=accepted_minutes_ago) if accepted_minutes_ago is not None else None,
        )
        self.db.add(order)
        self.db.commit()
        return order

    def test_summary_groups_and_urgent(self):
        self._order(OrderStatus.WAITING_FOR_COURIER, created_minutes_ago=5)
        self._order(OrderStatus.WAITING_FOR_COURIER, created_minutes_ago=30)  # urgent: waits > 20 min
        self._order(OrderStatus.DELIVERING, courier=self.courier, accepted_minutes_ago=90)  # urgent: > 60 min
        self._order(OrderStatus.AWAITING_CONFIRMATION, courier=self.courier)
        self._order(OrderStatus.COMPLETED, courier=self.courier, priority=OrderPriority.HIGH)  # finished: not urgent
        self._order(OrderStatus.DELIVERED, courier=self.courier)
        self._order(OrderStatus.CANCELED)
        summary = AdminPanelService.order_summary(self.db, NOW)
        self.assertEqual(summary, {"waiting": 2, "in_progress": 1, "awaiting": 1, "delivered": 2, "canceled": 1, "urgent": 2})

    def test_lists_search_and_detail(self):
        a = self._order(OrderStatus.WAITING_FOR_COURIER, created_minutes_ago=30)
        b = self._order(OrderStatus.ACCEPTED, courier=self.courier, accepted_minutes_ago=5, priority=OrderPriority.HIGH)
        urgent = AdminPanelService.list_orders(self.db, "urgent", now_utc=NOW)
        self.assertEqual([o["number"] for o in urgent], [b.number, a.number])
        self.assertEqual(urgent[0]["urgent_reason"], "Висока пріоритетність")
        waiting = AdminPanelService.list_orders(self.db, "waiting", now_utc=NOW)
        self.assertEqual(waiting[0]["size_label"], "Габарит")
        self.assertIn("Форум", waiting[0]["from_store"])
        found = admin_panel.panel_orders(None, "000002", self.admin, self.db)
        self.assertEqual([o["number"] for o in found], [b.number])
        self.assertEqual(found[0]["courier_name"], "Кур'єр")
        detail = admin_panel.panel_order_detail(a.id, self.admin, self.db)
        self.assertEqual(detail["status_label"], "Очікує кур'єра")
        with self.assertRaises(HTTPException) as ctx:
            admin_panel.panel_order_detail(999, self.admin, self.db)
        self.assertEqual(ctx.exception.status_code, 404)
        with self.assertRaises(HTTPException):
            admin_panel.panel_orders("bogus", None, self.admin, self.db)


if __name__ == "__main__":
    unittest.main()
