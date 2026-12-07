import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models.order import Order  # noqa: F401  (register mapper)
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.routers import admin_panel
from app.routers.auth import telegram_login
from app.schemas.admin_panel import PanelStaffCreate, PanelStaffUpdate
from app.schemas.auth import TelegramLoginRequest
from tests.test_telegram_auth import BOT_TOKEN, make_init_data


def _store(store_id, name):
    return Store(
        id=store_id, name=name, address=name, city="Lviv",
        latitude=49.0, longitude=24.0, network=StoreNetwork.JABKO, is_active=True,
    )


class TestAdminPanelApi(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([_store(2, "Форум"), _store(3, "Франка"), _store(9, "ТРЦ King Cross")])
        self.admin = User(full_name="Admin", role=UserRole.ADMIN, status=UserStatus.ACTIVE, telegram_id=1000)
        self.seller = User(full_name="Іван Продавець", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=2, telegram_id=1001)
        self.senior = User(full_name="Олена Старша", role=UserRole.SENIOR_SELLER, status=UserStatus.ACTIVE, store_id=3)
        self.courier = User(full_name="Кур'єр", role=UserRole.COURIER, status=UserStatus.ACTIVE, telegram_id=1002)
        self.db.add_all([self.admin, self.seller, self.senior, self.courier])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_stores_exclude_retired(self):
        ids = [s["id"] for s in admin_panel.panel_stores(self.admin, self.db)]
        self.assertEqual(ids, [2, 3])

    def test_staff_list_filters(self):
        all_staff = admin_panel.panel_staff(None, None, None, None, self.admin, self.db)
        self.assertEqual({s["full_name"] for s in all_staff}, {"Іван Продавець", "Олена Старша"})
        sellers = admin_panel.panel_staff(UserRole.SELLER, None, None, None, self.admin, self.db)
        self.assertEqual([s["role_label"] for s in sellers], ["Продавець-консультант"])
        by_store = admin_panel.panel_staff(None, 3, None, None, self.admin, self.db)
        self.assertEqual([s["full_name"] for s in by_store], ["Олена Старша"])
        with self.assertRaises(HTTPException):
            admin_panel.panel_staff(UserRole.COURIER, None, None, None, self.admin, self.db)

    def test_create_staff_returns_activation_code(self):
        created = admin_panel.panel_create_staff(
            PanelStaffCreate(full_name="Нова Людина", role=UserRole.DEPUTY_SENIOR_SELLER, store_id=2),
            self.admin, self.db,
        )
        self.assertEqual(created["role"], UserRole.DEPUTY_SENIOR_SELLER)
        self.assertTrue(created["activation_code"])
        self.assertFalse(created["telegram_linked"])

    def test_create_staff_rejects_retired_store_and_admin_role(self):
        with self.assertRaises(HTTPException):
            admin_panel.panel_create_staff(
                PanelStaffCreate(full_name="X Y", role=UserRole.SELLER, store_id=9), self.admin, self.db
            )
        with self.assertRaises(HTTPException):
            admin_panel.panel_create_staff(
                PanelStaffCreate(full_name="X Y", role=UserRole.ADMIN, store_id=2), self.admin, self.db
            )

    def test_update_deactivate_and_reset(self):
        updated = admin_panel.panel_update_staff(
            self.seller.id, PanelStaffUpdate(role=UserRole.SENIOR_SELLER, store_id=3), self.admin, self.db
        )
        self.assertEqual((updated["role"], updated["store_id"]), (UserRole.SENIOR_SELLER, 3))
        off = admin_panel.panel_deactivate_staff(self.seller.id, self.admin, self.db)
        self.assertEqual(off["status"], UserStatus.INACTIVE)
        on = admin_panel.panel_activate_staff(self.seller.id, self.admin, self.db)
        self.assertEqual(on["status"], UserStatus.ACTIVE)
        reset = admin_panel.panel_reset_staff_telegram(self.seller.id, self.admin, self.db)
        self.assertFalse(reset["telegram_linked"])
        self.assertTrue(reset["activation_code"])

    def test_non_staff_users_are_not_editable(self):
        with self.assertRaises(HTTPException) as ctx:
            admin_panel.panel_deactivate_staff(self.admin.id, self.admin, self.db)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_couriers_list(self):
        couriers = admin_panel.panel_couriers(self.admin, self.db)
        self.assertEqual([c["full_name"] for c in couriers], ["Кур'єр"])

    def test_telegram_login_issues_token_only_for_valid_signature(self):
        with patch("app.routers.auth.settings") as s, patch(
            "app.core.security.settings"
        ) as sec:
            s.BOT_TOKEN = BOT_TOKEN
            s.WEBAPP_INIT_DATA_MAX_AGE_SECONDS = 86400
            sec.SECRET_KEY = "x" * 40
            sec.ALGORITHM = "HS256"
            sec.ACCESS_TOKEN_EXPIRE_MINUTES = 60
            token = telegram_login(TelegramLoginRequest(init_data=make_init_data(user_id=1000)), self.db)
            self.assertTrue(token.access_token)
            with self.assertRaises(HTTPException) as ctx:
                telegram_login(TelegramLoginRequest(init_data=make_init_data(user_id=1000, tamper=True)), self.db)
            self.assertEqual(ctx.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
