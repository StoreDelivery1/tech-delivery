import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.bot.utils.order_formatter import format_order
from app.core.store_location_mapping import EXCLUDED_STORE_IDS
from app.database.base import Base
from app.models.order import Order, OrderPriority, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.routers.stores import get_store as get_store_endpoint
from app.routers.stores import delete_store as delete_store_endpoint
from app.routers.stores import get_stores as get_stores_endpoint
from app.schemas.store import StoreCreate
from app.services.store_service import StoreService


class TestStoreServiceExclusions(unittest.TestCase):
    def test_excluded_store_id_set_matches_business_decision(self):
        self.assertEqual(EXCLUDED_STORE_IDS, {1, 9, 10, 13, 14, 24, 28})
        self.assertTrue(EXCLUDED_STORE_IDS.isdisjoint({31, 39, 40, 43, 44, 54, 58}))

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(
            full_name="API User",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
        )
        self.active_store = self._create_store("Active Store", store_id=100)
        self.inactive_store = self._create_store(
            "Inactive Store",
            store_id=101,
            is_active=False,
        )
        self.excluded_id_store = self._create_store(
            "Legacy Store",
            store_id=1,
            is_active=True,
        )
        self.other_excluded_stores = [
            self._create_store(f"Legacy Store {store_id}", store_id=store_id)
            for store_id in sorted(EXCLUDED_STORE_IDS - {1})
        ]
        self.previous_excluded_id_stores = [
            self._create_store(f"Previously Excluded Store {store_id}", store_id=store_id)
            for store_id in (31, 39, 40, 43, 44, 54, 58)
        ]
        self.excluded_name_store = self._create_store("Ябко Львів (ТЦ Great)")
        self.similar_name_store = self._create_store("Great Northern Store")
        self.db.add(self.user)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_store(
        self,
        name: str,
        *,
        store_id: int | None = None,
        is_active: bool = True,
    ) -> Store:
        store = Store(
            id=store_id,
            name=name,
            address=f"{name} address",
            city="Lviv",
            latitude=49.0,
            longitude=24.0,
            network=StoreNetwork.APPLE_ROOM,
            is_active=is_active,
        )
        self.db.add(store)
        self.db.flush()
        return store

    def test_working_catalogs_exclude_inactive_ids_and_location_names(self):
        expected_catalog = sorted(
            [
                self.active_store,
                *self.previous_excluded_id_stores,
                self.similar_name_store,
            ],
            key=lambda store: store.id,
        )
        self.assertEqual(StoreService.get_stores(self.db), expected_catalog)
        self.assertEqual(
            StoreService.get_stores_by_network(self.db, StoreNetwork.APPLE_ROOM),
            expected_catalog,
        )
        self.assertEqual(
            StoreService.search_stores(self.db, "Great", StoreNetwork.APPLE_ROOM),
            [self.similar_name_store],
        )

    def test_archived_store_remains_available_for_historical_lookup_only(self):
        self.assertIs(StoreService.get_store(self.db, self.excluded_id_store.id), self.excluded_id_store)
        with self.assertRaisesRegex(ValueError, "not available"):
            StoreService.get_active_store(self.db, self.excluded_id_store.id)
        with self.assertRaisesRegex(ValueError, "not available"):
            StoreService.get_active_store(self.db, self.inactive_store.id)
        with self.assertRaisesRegex(ValueError, "not available"):
            StoreService.get_active_store(self.db, self.excluded_name_store.id)

    def test_previous_excluded_ids_are_available_when_their_names_are_not_excluded(self):
        for store in self.previous_excluded_id_stores:
            with self.subTest(store_id=store.id):
                self.assertIs(StoreService.get_active_store(self.db, store.id), store)

    def test_store_api_catalog_hides_excluded_store_and_item_endpoint_keeps_history(self):
        catalog = get_stores_endpoint(current_user=self.user, db=self.db)
        expected_catalog = sorted(
            [
                self.active_store,
                *self.previous_excluded_id_stores,
                self.similar_name_store,
            ],
            key=lambda store: store.id,
        )
        self.assertEqual(catalog, expected_catalog)

        historical_store = get_store_endpoint(
            store_id=self.excluded_id_store.id,
            current_user=self.user,
            db=self.db,
        )
        self.assertEqual(historical_store.name, "Legacy Store")

    def test_historical_order_can_still_display_archived_store_name(self):
        order = Order(
            number="HIST-001",
            from_store_id=self.excluded_id_store.id,
            to_store_id=self.active_store.id,
            created_by=self.user.id,
            description="Historical order",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.COMPLETED,
        )
        self.db.add(order)
        self.db.commit()

        self.assertIn("Legacy Store", format_order(order))

    def test_delete_rejects_all_stores_without_changing_them(self):
        stores = [
            self.active_store,
            self.inactive_store,
            self.excluded_id_store,
            *self.other_excluded_stores,
            *self.previous_excluded_id_stores,
            self.excluded_name_store,
        ]
        for store in stores:
            with self.subTest(store_id=store.id):
                with self.assertRaisesRegex(ValueError, "cannot be physically deleted"):
                    StoreService.delete_store(self.db, store.id)

                self.db.expire_all()
                persisted = self.db.get(Store, store.id)
                self.assertIsNotNone(persisted)
                self.assertEqual(persisted.name, store.name)

    def test_delete_endpoint_returns_conflict_for_each_excluded_id(self):
        excluded_stores = [self.excluded_id_store, *self.other_excluded_stores]
        for store in excluded_stores:
            with self.subTest(store_id=store.id):
                with self.assertRaises(HTTPException) as raised:
                    delete_store_endpoint(
                        store_id=store.id,
                        current_user=self.user,
                        db=self.db,
                    )

                self.assertEqual(raised.exception.status_code, 409)
                self.db.expire_all()
                self.assertIsNotNone(self.db.get(Store, store.id))

    def test_delete_rejects_store_referenced_by_historical_order(self):
        order = Order(
            number="HIST-DELETE-001",
            from_store_id=self.active_store.id,
            to_store_id=self.excluded_id_store.id,
            created_by=self.user.id,
            description="Historical order",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.COMPLETED,
        )
        self.db.add(order)
        self.db.commit()

        with self.assertRaisesRegex(ValueError, "cannot be physically deleted"):
            StoreService.delete_store(self.db, self.active_store.id)

        self.db.expire_all()
        self.assertIsNotNone(self.db.get(Store, self.active_store.id))
        self.assertIsNotNone(self.db.get(Order, order.id))

        with self.assertRaises(HTTPException) as raised:
            delete_store_endpoint(
                store_id=self.active_store.id,
                current_user=self.user,
                db=self.db,
            )
        self.assertEqual(raised.exception.status_code, 409)

    def test_delete_rejects_store_referenced_by_user(self):
        linked_store = self._create_store("Linked Store")
        linked_user = User(
            full_name="Linked User",
            role=UserRole.SELLER,
            status=UserStatus.ACTIVE,
            store_id=linked_store.id,
        )
        self.db.add(linked_user)
        self.db.commit()

        with self.assertRaisesRegex(ValueError, "cannot be physically deleted"):
            StoreService.delete_store(self.db, linked_store.id)

        self.db.expire_all()
        self.assertIsNotNone(self.db.get(Store, linked_store.id))
        self.assertIsNotNone(self.db.get(User, linked_user.id))

    def test_delete_unknown_store_still_returns_not_found(self):
        with self.assertRaisesRegex(ValueError, "Store not found"):
            StoreService.delete_store(self.db, 999999)

    def test_store_mutations_reject_excluded_names(self):
        with self.assertRaisesRegex(ValueError, "excluded"):
            StoreService.create_store(
                self.db,
                StoreCreate(
                    name="King-Cross",
                    address="Address",
                    city="Lviv",
                    latitude=49.0,
                    longitude=24.0,
                    network=StoreNetwork.JABKO,
                ),
            )

        with self.assertRaisesRegex(ValueError, "excluded"):
            StoreService.update_store(
                self.db,
                self.active_store.id,
                StoreCreate(
                    name="Victoria Gardens",
                    address="Address",
                    city="Lviv",
                    latitude=49.0,
                    longitude=24.0,
                    network=StoreNetwork.JABKO,
                ),
            )


if __name__ == "__main__":
    unittest.main()
