import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bot.handlers import admin as admin_handlers
from app.database.base import Base
from app.models.order import Order, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.services.courier_service import CourierService
from app.services.manager_service import ManagerService
from app.services.order_query_service import OrderQueryService


class TestDeliveredStatusCounts(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Store(id=1, name="A", address="A", city="L", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
            Store(id=2, name="B", address="B", city="L", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
        ])
        self.seller = User(full_name="S", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=1)
        self.courier = User(full_name="C", role=UserRole.COURIER, status=UserStatus.ACTIVE)
        self.db.add_all([self.seller, self.courier])
        self.db.commit()
        statuses = [
            OrderStatus.COMPLETED, OrderStatus.COMPLETED, OrderStatus.DELIVERED,
            OrderStatus.AWAITING_CONFIRMATION, OrderStatus.DELIVERY_PROBLEM,
            OrderStatus.DELIVERING, OrderStatus.CANCELED,
        ]
        for n, st in enumerate(statuses, start=1):
            self.db.add(Order(number=f"2026-{n:06d}", from_store_id=1, to_store_id=2, created_by=self.seller.id,
                              courier_id=self.courier.id, description="x", status=st))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_admin_orders_menu_counts_confirmed_orders_as_delivered(self):
        message = MagicMock()
        message.answer = AsyncMock()
        with patch.object(admin_handlers, "SessionLocal", lambda: Session(self.engine)):
            asyncio.run(admin_handlers.admin_orders_handler(message))
        labels = [b.text for row in message.answer.call_args.kwargs["reply_markup"].inline_keyboard for b in row]
        self.assertIn("✅ Доставлені (3)", labels)

    def test_seller_orders_do_not_disappear(self):
        active, completed = ManagerService.get_my_created_orders(self.db, self.seller.id)
        self.assertEqual(
            sorted(o.status.value for o in active),
            ["AWAITING_CONFIRMATION", "DELIVERING", "DELIVERY_PROBLEM"],
        )
        self.assertEqual(len(completed), 4)  # 2 COMPLETED + 1 DELIVERED + 1 CANCELED

    def test_courier_queries_treat_completed_as_finished(self):
        active = OrderQueryService.get_active_by_courier(self.db, self.courier.id)
        delivered = OrderQueryService.get_delivered_by_courier(self.db, self.courier.id)
        self.assertEqual(len(active), 3)
        self.assertEqual(len(delivered), 3)


if __name__ == "__main__":
    unittest.main()
