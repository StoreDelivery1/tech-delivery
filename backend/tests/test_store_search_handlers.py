import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bot.handlers import manager as manager_handlers
from app.bot.handlers import product_order as product_handlers
from app.bot.states.manager import ManagerOrderState
from app.database.base import Base
from app.models.order import Order
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus


class FakeState:
    def __init__(self, data=None):
        self.data = dict(data or {})
        self.state = None

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **kw):
        self.data.update(kw)

    async def set_state(self, state):
        self.state = state

    async def clear(self):
        self.data, self.state = {}, None


def _message(text, user_id=700):
    msg = MagicMock()
    msg.text = text
    msg.from_user = SimpleNamespace(id=user_id)
    msg.answer = AsyncMock()
    return msg


def _labels(markup):
    return [b.text for row in markup.inline_keyboard for b in row]


class TestStoreSearchHandlers(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        db = Session(self.engine)
        db.add_all([
            Store(id=25, name="Форум", address="Форум", city="Львів", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
            Store(id=12, name="ТЦ Форум", address="Під Дубом 7Б", city="Львів", latitude=0, longitude=0, network=StoreNetwork.APPLE_ROOM, is_active=True),
            Store(id=22, name="Театральна", address="Театральна", city="Львів", latitude=0, longitude=0, network=StoreNetwork.JABKO, is_active=True),
        ])
        seller = User(full_name="S", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=25, telegram_id=700)
        db.add(seller)
        db.commit()
        db.add_all([
            Order(number="2026-000001", from_store_id=25, to_store_id=22, created_by=seller.id, description="x"),
            Order(number="2026-000002", from_store_id=22, to_store_id=25, created_by=seller.id, description="x"),
        ])
        db.commit()
        db.close()
        self.patches = [
            patch.object(manager_handlers, "SessionLocal", lambda: Session(self.engine)),
            patch.object(product_handlers, "SessionLocal", lambda: Session(self.engine)),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.engine.dispose()

    def test_start_shows_frequent_destinations(self):
        state, msg = FakeState(), _message("📦 Створити заявку")
        asyncio.run(manager_handlers.start_manager_order(msg, state))
        markup = msg.answer.call_args.kwargs["reply_markup"]
        labels = _labels(markup)
        self.assertTrue(any("Театральна" in l for l in labels))
        self.assertIn("📋 Усі магазини за мережами", labels)
        self.assertEqual(state.state, ManagerOrderState.waiting_for_destination_store)

    def test_text_search_auto_selects_and_never_offers_own_store(self):
        state = FakeState()
        msg = _message("teatralna")
        asyncio.run(manager_handlers.process_destination_store(msg, state))
        self.assertEqual(state.data["destination_store_id"], 22)
        self.assertEqual(state.state, ManagerOrderState.waiting_for_description)

        state, msg = FakeState(), _message("фор")
        asyncio.run(manager_handlers.process_destination_store(msg, state))
        # own store «Форум» (25) is excluded, so only Appleroom «ТЦ Форум» is chosen
        self.assertEqual(state.data["destination_store_id"], 12)

    def test_own_store_button_is_rejected(self):
        callback = MagicMock()
        callback.data = "manager_select_store:25"
        callback.from_user = SimpleNamespace(id=700)
        callback.answer = AsyncMock()
        state = FakeState()
        asyncio.run(manager_handlers.select_store(callback, state))
        self.assertIn("ваш магазин", callback.answer.call_args.args[0])
        self.assertNotIn("destination_store_id", state.data)

    def test_product_order_search_by_text(self):
        state = FakeState({"destination_store_id": 25})
        msg = _message("ajhev")  # «форум» typed in the English layout
        asyncio.run(product_handlers.search_product_source_store(msg, state))
        labels = _labels(msg.answer.call_args.kwargs["reply_markup"])
        self.assertEqual(len(labels), 1)
        self.assertIn("Форум", labels[0])
        self.assertIn("Appleroom", labels[0])


if __name__ == "__main__":
    unittest.main()
