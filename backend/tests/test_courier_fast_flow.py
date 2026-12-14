import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bot.handlers import courier as courier_handlers
from app.bot.handlers import manager_delivery_confirmation as confirm_handlers
from app.database.base import Base
from app.models.order import Order, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import CourierAvailability, User, UserRole, UserStatus
from app.services.courier_service import CourierService


def _callback(data, user_id):
    cb = MagicMock()
    cb.data = data
    cb.from_user = SimpleNamespace(id=user_id)
    cb.answer = AsyncMock()
    cb.message = MagicMock()
    cb.message.edit_text = AsyncMock()
    cb.message.edit_reply_markup = AsyncMock()
    cb.message.answer = AsyncMock()
    return cb


class _FastFlowBase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        db = Session(self.engine)
        db.add_all([
            Store(id=1, name="Форум", address="Форум", city="L", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
            Store(id=2, name="Франка", address="Франка", city="L", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
        ])
        seller = User(full_name="S", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=1, telegram_id=10)
        receiver = User(full_name="R", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=2, telegram_id=20)
        courier = User(full_name="C", role=UserRole.COURIER, status=UserStatus.ACTIVE,
                       availability=CourierAvailability.BUSY, telegram_id=30)
        db.add_all([seller, receiver, courier])
        db.commit()
        self.courier_id, self.seller_id = courier.id, seller.id
        for n in range(1, 4):
            db.add(Order(number=f"2026-00000{n}", from_store_id=1, to_store_id=2, created_by=seller.id,
                         courier_id=courier.id, description=f"чохол {n}", status=OrderStatus.ACCEPTED))
        db.commit()
        db.close()
        factory = lambda: Session(self.engine)
        self.patches = [
            patch.object(courier_handlers, "SessionLocal", factory),
            patch.object(confirm_handlers, "SessionLocal", factory),
            patch.object(courier_handlers, "bot", MagicMock(send_message=AsyncMock())),
            patch.object(confirm_handlers, "bot", MagicMock(send_message=AsyncMock())),
            patch("app.services.notification_service.NotificationService._edit_or_resend_manager_message", new=AsyncMock()),
            patch("app.services.distribution_service.DistributionService.distribute_next_waiting_order", new=AsyncMock()),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.engine.dispose()

    def statuses(self):
        with Session(self.engine) as db:
            return [o.status for o in db.query(Order).order_by(Order.id)]



class TestCourierFastFlow(_FastFlowBase):
    def test_single_order_takes_one_tap_per_step_and_shows_next_button(self):
        cb = _callback("pickup:1", 30)
        asyncio.run(courier_handlers.pickup_order_callback(cb))
        self.assertEqual(self.statuses()[0], OrderStatus.DELIVERING)
        markup = cb.message.edit_text.call_args.kwargs["reply_markup"]
        self.assertIn("📍 Передано магазину", [b.text for row in markup.inline_keyboard for b in row])

        cb = _callback("delivered:1", 30)
        with patch("app.services.notification_service.NotificationService.notify_delivery_confirmation_request", new=AsyncMock()):
            asyncio.run(courier_handlers.delivered_order_callback(cb))
        self.assertEqual(self.statuses()[0], OrderStatus.AWAITING_CONFIRMATION)

    def test_batch_pickup_handover_and_store_confirms_all_at_once(self):
        asyncio.run(courier_handlers.pickup_all_callback(_callback("pickup_all:1", 30)))
        self.assertEqual(self.statuses(), [OrderStatus.DELIVERING] * 3)

        with patch("app.services.notification_service.NotificationService.notify_batch_confirmation_request", new=AsyncMock()) as notify:
            asyncio.run(courier_handlers.deliver_all_callback(_callback("deliver_all:2", 30)))
        self.assertEqual(self.statuses(), [OrderStatus.AWAITING_CONFIRMATION] * 3)
        self.assertEqual(len(notify.call_args.args[2]), 3)

        cb = _callback(f"confirm_batch:{self.courier_id}:2", 20)
        asyncio.run(confirm_handlers.confirm_batch_callback(cb))
        self.assertEqual(self.statuses(), [OrderStatus.COMPLETED] * 3)
        with Session(self.engine) as db:
            self.assertEqual(db.get(User, self.courier_id).availability, CourierAvailability.AVAILABLE)

    def test_other_store_cannot_confirm_batch(self):
        asyncio.run(courier_handlers.pickup_all_callback(_callback("pickup_all:1", 30)))
        with patch("app.services.notification_service.NotificationService.notify_batch_confirmation_request", new=AsyncMock()):
            asyncio.run(courier_handlers.deliver_all_callback(_callback("deliver_all:2", 30)))
        cb = _callback(f"confirm_batch:{self.courier_id}:2", 10)  # seller of store 1
        asyncio.run(confirm_handlers.confirm_batch_callback(cb))
        self.assertEqual(self.statuses(), [OrderStatus.AWAITING_CONFIRMATION] * 3)

    def test_batch_groups_only_for_two_or_more(self):
        with Session(self.engine) as db:
            orders = CourierService.get_orders(db, self.courier_id)
            pickup, handover = CourierService.batch_groups(orders)
        self.assertEqual({k: len(v) for k, v in pickup.items()}, {1: 3})
        self.assertEqual(handover, {})


if __name__ == "__main__":
    unittest.main()


class FakeState:
    def __init__(self):
        self.data = {}

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **kw):
        self.data.update(kw)


class TestCourierChecklist(_FastFlowBase):
    def setUp(self):
        super().setUp()
        with Session(self.engine) as db:
            db.add(Store(id=3, name="Театральна", address="Т", city="L", latitude=0, longitude=0,
                         network=StoreNetwork.JABKO, is_active=True))
            db.add(Order(number="2026-000004", from_store_id=3, to_store_id=1, created_by=self.seller_id,
                         courier_id=self.courier_id, description="зарядка", status=OrderStatus.ACCEPTED))
            db.commit()

    def labels(self, cb):
        markup = cb.message.edit_text.call_args.kwargs["reply_markup"]
        return [b.text for row in markup.inline_keyboard for b in row]

    def test_pick_only_marked_orders_from_different_stores(self):
        state = FakeState()
        cb = _callback("cl:p:open", 30)
        asyncio.run(courier_handlers.checklist_callback(cb, state))
        text = cb.message.answer.call_args.args[0]
        self.assertIn("Відмічено: 0 з 4", text)

        for data in ("cl:p:o:1", "cl:p:o:4"):
            cb = _callback(data, 30)
            asyncio.run(courier_handlers.checklist_callback(cb, state))
        self.assertIn("✅ Забрав відмічені (2)", self.labels(cb))

        cb = _callback("cl:p:go", 30)
        asyncio.run(courier_handlers.checklist_callback(cb, state))
        self.assertEqual(
            self.statuses(),
            [OrderStatus.DELIVERING, OrderStatus.ACCEPTED, OrderStatus.ACCEPTED, OrderStatus.DELIVERING],
        )
        self.assertIn("Ще не забрано: 2", cb.message.edit_text.call_args.args[0])

    def test_store_toggle_and_handover_notifies_each_store_once(self):
        state = FakeState()
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:p:open", 30), state))
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:p:s:1", 30), state))
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:p:o:4", 30), state))
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:p:go", 30), state))
        self.assertEqual(self.statuses(), [OrderStatus.DELIVERING] * 4)

        asyncio.run(courier_handlers.checklist_callback(_callback("cl:h:open", 30), state))
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:h:s:2", 30), state))
        asyncio.run(courier_handlers.checklist_callback(_callback("cl:h:s:1", 30), state))
        with patch("app.services.notification_service.NotificationService.notify_batch_confirmation_request", new=AsyncMock()) as notify:
            asyncio.run(courier_handlers.checklist_callback(_callback("cl:h:go", 30), state))
        self.assertEqual(self.statuses(), [OrderStatus.AWAITING_CONFIRMATION] * 4)
        self.assertEqual(sorted(len(c.args[2]) for c in notify.call_args_list), [1, 3])

    def test_go_without_selection_is_refused(self):
        state = FakeState()
        cb = _callback("cl:p:go", 30)
        asyncio.run(courier_handlers.checklist_callback(cb, state))
        self.assertTrue(cb.answer.call_args.kwargs.get("show_alert"))
        self.assertEqual(self.statuses(), [OrderStatus.ACCEPTED] * 4)


class TestCourierOrdersPanel(_FastFlowBase):
    def panel_labels(self, markup):
        return [b.text for row in markup.inline_keyboard for b in row]

    def test_panel_changes_status_in_place(self):
        with Session(self.engine) as db:
            text, markup = courier_handlers._orders_panel(CourierService.get_orders(db, self.courier_id))
        self.assertIn("забрати: 3", text)
        self.assertTrue(any(l.startswith("📦 Забрав · №1 Форум → Франка") for l in self.panel_labels(markup)))

        cb = _callback("pn:pick:1", 30)
        asyncio.run(courier_handlers.orders_panel_callback(cb))
        self.assertEqual(self.statuses()[0], OrderStatus.DELIVERING)
        labels = self.panel_labels(cb.message.edit_text.call_args.kwargs["reply_markup"])
        self.assertIn("📍 Передав · №1 → Франка", labels)
        self.assertIn("забрано", cb.answer.call_args.args[0])

        cb = _callback("pn:hand:1", 30)
        with patch("app.services.notification_service.NotificationService.notify_delivery_confirmation_request", new=AsyncMock()):
            asyncio.run(courier_handlers.orders_panel_callback(cb))
        self.assertEqual(self.statuses()[0], OrderStatus.AWAITING_CONFIRMATION)
        labels = self.panel_labels(cb.message.edit_text.call_args.kwargs["reply_markup"])
        self.assertFalse(any("№1 " in l for l in labels))

    def test_stale_button_does_not_break_panel(self):
        asyncio.run(courier_handlers.orders_panel_callback(_callback("pn:pick:1", 30)))
        cb = _callback("pn:pick:1", 30)  # pressed again on an old panel
        asyncio.run(courier_handlers.orders_panel_callback(cb))
        self.assertTrue(cb.answer.call_args.args[0].startswith("❌"))
        cb.message.edit_text.assert_called()
