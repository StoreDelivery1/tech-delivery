import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.store_location_mapping import EXCLUDED_STORE_IDS
from app.database.base import Base
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.routers.admin import create_user as create_admin_user
from app.routers.users import create_user, update_user
from app.schemas.user import UserCreate, UserUpdate
from app.services.user_service import UserService


class TestUserServiceStoreGuard(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.target_stores = [
            self._create_store(store_id, f"Archived Store {store_id}")
            for store_id in sorted(EXCLUDED_STORE_IDS)
        ]
        self.active_store = self._create_store(None, "Active Store")
        self.inactive_store = self._create_store(
            None,
            "Inactive Store",
            is_active=False,
        )
        self.existing_user = User(
            full_name="Original User",
            telegram_id=123456,
            username="original",
            role=UserRole.SELLER,
            status=UserStatus.ACTIVE,
            store_id=self.active_store.id,
        )
        self.admin = User(
            full_name="Administrator",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
        )
        self.db.add_all([self.existing_user, self.admin])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_store(
        self,
        store_id: int | None,
        name: str,
        *,
        is_active: bool = True,
    ) -> Store:
        store = Store(
            id=store_id,
            name=name,
            address="Address",
            city="Lviv",
            latitude=49.0,
            longitude=24.0,
            network=StoreNetwork.APPLE_ROOM,
            is_active=is_active,
        )
        self.db.add(store)
        self.db.flush()
        return store

    def _user_create(
        self,
        role: UserRole,
        store_id: int | None,
        *,
        full_name: str = "New User",
    ) -> UserCreate:
        return UserCreate(
            full_name=full_name,
            role=role,
            store_id=store_id,
        )

    def test_create_rejects_all_excluded_store_ids_without_creating_user(self):
        for store in self.target_stores:
            with self.subTest(store_id=store.id):
                with self.assertRaisesRegex(ValueError, "not available"):
                    UserService.create(
                        self.db,
                        self._user_create(UserRole.SELLER, store.id),
                    )

        self.assertEqual(self.db.query(User).count(), 2)

    def test_update_rejects_all_excluded_store_ids_without_changing_user(self):
        for store in self.target_stores:
            with self.subTest(store_id=store.id):
                with self.assertRaisesRegex(ValueError, "not available"):
                    UserService.update(
                        self.db,
                        self.existing_user,
                        UserUpdate(
                            full_name="Must Not Change",
                            status=UserStatus.INACTIVE,
                            store_id=store.id,
                        ),
                    )

                self.db.refresh(self.existing_user)
                self.assertEqual(self.existing_user.full_name, "Original User")
                self.assertEqual(self.existing_user.telegram_id, 123456)
                self.assertEqual(self.existing_user.username, "original")
                self.assertEqual(self.existing_user.role, UserRole.SELLER)
                self.assertEqual(self.existing_user.status, UserStatus.ACTIVE)
                self.assertEqual(self.existing_user.store_id, self.active_store.id)

    def test_create_and_update_reject_other_inactive_store(self):
        for operation in ("create", "update"):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(ValueError, "not available"):
                    if operation == "create":
                        UserService.create(
                            self.db,
                            self._user_create(UserRole.SELLER, self.inactive_store.id),
                        )
                    else:
                        UserService.update(
                            self.db,
                            self.existing_user,
                            UserUpdate(store_id=self.inactive_store.id),
                        )

        self.db.refresh(self.existing_user)
        self.assertEqual(self.existing_user.store_id, self.active_store.id)
        self.assertEqual(self.db.query(User).count(), 2)

    def test_active_store_assignment_and_existing_none_rules_are_preserved(self):
        with patch("app.services.user_service.ActivationService.assign_activation_code"):
            created = UserService.create(
                self.db,
                self._user_create(UserRole.SELLER, self.active_store.id),
            )
        self.assertEqual(created.store_id, self.active_store.id)

        updated = UserService.update(
            self.db,
            self.existing_user,
            UserUpdate(store_id=None),
        )
        self.assertIsNone(updated.store_id)
        self.assertEqual(updated.role, UserRole.SELLER)
        self.assertEqual(updated.status, UserStatus.ACTIVE)

        admin_without_store = UserService.create(
            self.db,
            self._user_create(UserRole.ADMIN, None, full_name="Admin without store"),
        )
        self.assertIsNone(admin_without_store.store_id)

        with self.assertRaisesRegex(ValueError, "store_id"):
            UserService.create(
                self.db,
                self._user_create(UserRole.SENIOR_SELLER, None),
            )

    def test_admin_role_cannot_submit_excluded_store_id(self):
        target_store = self.target_stores[0]
        with self.assertRaisesRegex(ValueError, "not available"):
            UserService.create(
                self.db,
                self._user_create(UserRole.ADMIN, target_store.id),
            )

        with self.assertRaisesRegex(ValueError, "not available"):
            UserService.update(
                self.db,
                self.admin,
                UserUpdate(store_id=target_store.id),
            )
        self.db.refresh(self.admin)
        self.assertIsNone(self.admin.store_id)
        self.assertEqual(self.admin.role, UserRole.ADMIN)
        self.assertEqual(self.admin.status, UserStatus.ACTIVE)

    def test_user_api_post_and_patch_cannot_bypass_service_guard(self):
        target_store = self.target_stores[0]
        with self.assertRaises(HTTPException) as create_error:
            create_user(
                user=self._user_create(UserRole.SELLER, target_store.id),
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(create_error.exception.status_code, 400)
        self.assertEqual(self.db.query(User).count(), 2)

        with self.assertRaises(HTTPException) as update_error:
            update_user(
                user_id=self.existing_user.id,
                data=UserUpdate(
                    full_name="Must Not Change",
                    store_id=target_store.id,
                ),
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(update_error.exception.status_code, 400)
        self.db.refresh(self.existing_user)
        self.assertEqual(self.existing_user.full_name, "Original User")
        self.assertEqual(self.existing_user.store_id, self.active_store.id)

    def test_user_api_admin_role_cannot_submit_excluded_store_id(self):
        target_store = self.target_stores[0]
        with self.assertRaises(HTTPException) as create_error:
            create_user(
                user=self._user_create(UserRole.ADMIN, target_store.id),
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(create_error.exception.status_code, 400)

        with self.assertRaises(HTTPException) as update_error:
            update_user(
                user_id=self.admin.id,
                data=UserUpdate(
                    role=UserRole.ADMIN,
                    status=UserStatus.INACTIVE,
                    store_id=target_store.id,
                ),
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(update_error.exception.status_code, 400)
        self.db.refresh(self.admin)
        self.assertEqual(self.admin.role, UserRole.ADMIN)
        self.assertEqual(self.admin.status, UserStatus.ACTIVE)
        self.assertIsNone(self.admin.store_id)

    def test_administrative_user_api_cannot_bypass_service_guard(self):
        target_store = self.target_stores[0]
        with self.assertRaises(HTTPException) as error:
            create_admin_user(
                user=self._user_create(UserRole.SELLER, target_store.id),
                current_user=self.admin,
                db=self.db,
            )

        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(self.db.query(User).count(), 2)


if __name__ == "__main__":
    unittest.main()
