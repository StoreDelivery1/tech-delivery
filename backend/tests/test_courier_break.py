import asyncio
import unittest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bot.keyboards.main_menu import COURIER_BREAK_END, COURIER_BREAK_START, courier_main_menu
from app.database.base import Base
from app.models.order import Order, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import CourierAvailability, User, UserRole, UserStatus
from app.services import courier_break_watcher
from app.services.courier_service import CourierService

T0 = datetime(2026, 12, 10, 10, 0)


def _texts(markup):
    return [b.text for row in markup.keyboard for b in row]


class TestCourierBreak(unittest.TestCase):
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
        self.seller = User(full_name="S", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=1)
        self.courier = User(
            full_name="C", role=UserRole.COURIER, status=UserStatus.ACTIVE,
            availability=CourierAvailability.AVAILABLE, telegram_id=555,
        )
        self.db.add_all([self.seller, self.courier])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_full_break_cycle(self):
        c = CourierService.start_break(self.db, self.courier.id, now=T0)
        self.assertEqual(c.availability, CourierAvailability.ON_BREAK)
        self.assertEqual(CourierService.break_ends_at(c), T0 + timedelta(hours=1))
        self.assertIn(COURIER_BREAK_END, _texts(courier_main_menu(c)))

        self.assertEqual(CourierService.due_break_warnings(self.db, T0 + timedelta(minutes=49)), [])
        warned = CourierService.due_break_warnings(self.db, T0 + timedelta(minutes=50))
        self.assertEqual([u.id for u in warned], [self.courier.id])
        # reminder is sent only once
        self.assertEqual(CourierService.due_break_warnings(self.db, T0 + timedelta(minutes=55)), [])

        self.assertEqual(CourierService.expire_breaks(self.db, T0 + timedelta(minutes=59)), [])
        ended = CourierService.expire_breaks(self.db, T0 + timedelta(minutes=60))
        self.assertEqual([u.id for u in ended], [self.courier.id])
        self.db.refresh(self.courier)
        self.assertEqual(self.courier.availability, CourierAvailability.AVAILABLE)
        self.assertIsNone(self.courier.break_started_at)
        self.assertFalse(self.courier.break_warning_sent)

    def test_early_return_and_guards(self):
        CourierService.start_break(self.db, self.courier.id, now=T0)
        with self.assertRaises(ValueError):
            CourierService.start_break(self.db, self.courier.id)
        c = CourierService.end_break(self.db, self.courier.id)
        self.assertEqual(c.availability, CourierAvailability.AVAILABLE)
        self.assertIn(COURIER_BREAK_START, _texts(courier_main_menu(c)))
        with self.assertRaises(ValueError):
            CourierService.end_break(self.db, self.courier.id)

    def test_cannot_break_with_active_order_or_offline(self):
        self.db.add(Order(number="2026-000001", from_store_id=1, to_store_id=2, created_by=self.seller.id,
                          courier_id=self.courier.id, description="x", status=OrderStatus.PICKED_UP))
        self.db.commit()
        with self.assertRaises(ValueError):
            CourierService.start_break(self.db, self.courier.id)
        self.courier.availability = CourierAvailability.OFFLINE
        self.db.commit()
        with self.assertRaises(ValueError):
            CourierService.start_break(self.db, self.courier.id)
        self.assertNotIn(COURIER_BREAK_START, _texts(courier_main_menu(self.courier)))

    def test_cannot_accept_orders_on_break_and_end_shift_clears_break(self):
        order = Order(number="2026-000002", from_store_id=1, to_store_id=2, created_by=self.seller.id,
                      description="x", status=OrderStatus.WAITING_FOR_COURIER)
        self.db.add(order)
        self.db.commit()
        CourierService.start_break(self.db, self.courier.id, now=T0)
        with self.assertRaisesRegex(ValueError, "обіді"):
            CourierService.accept_order(self.db, order.id, self.courier.id)
        c = CourierService.end_shift(self.db, self.courier.id)
        self.assertEqual(c.availability, CourierAvailability.OFFLINE)
        self.assertIsNone(c.break_started_at)

    def test_watcher_sends_reminder_and_end_message(self):
        CourierService.start_break(self.db, self.courier.id, now=datetime.utcnow() - timedelta(minutes=61))
        bot = MagicMock()
        bot.send_message = AsyncMock()
        factory = lambda: Session(self.engine)
        with patch.object(courier_break_watcher, "SessionLocal", factory), patch(
            "app.services.distribution_service.DistributionService.distribute_next_waiting_order",
            new=AsyncMock(),
        ):
            asyncio.run(courier_break_watcher.process_breaks_once(bot))
        texts = [call.args[1] for call in bot.send_message.call_args_list]
        self.assertTrue(any("Обід завершено" in t for t in texts))
        self.db.expire_all()
        self.assertEqual(self.db.get(User, self.courier.id).availability, CourierAvailability.AVAILABLE)


if __name__ == "__main__":
    unittest.main()
