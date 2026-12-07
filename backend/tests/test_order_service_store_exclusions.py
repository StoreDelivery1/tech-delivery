import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.base import Base
from app.models.order import Order
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.schemas.order import OrderCreate
from app.services.order_service import OrderService


class TestOrderServiceStoreExclusions(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.source = self._create_store("Source Store", store_id=100)
        self.destination = self._create_store("Destination Store", store_id=101)
        self.inactive_store = self._create_store(
            "Inactive Store",
            store_id=102,
            is_active=False,
        )
        self.excluded_id_store = self._create_store(
            "Legacy Store",
            store_id=1,
            is_active=True,
        )
        self.manager = User(
            telegram_id=9001,
            full_name="Manager",
            role=UserRole.SENIOR_SELLER,
            status=UserStatus.ACTIVE,
            store_id=self.destination.id,
        )
        self.db.add(self.manager)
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

    def test_regular_order_rejects_inactive_or_excluded_destination(self):
        for store_id in (self.inactive_store.id, self.excluded_id_store.id):
            with self.subTest(store_id=store_id):
                with self.assertRaises(ValueError):
                    OrderService.create_order(
                        db=self.db,
                        order=OrderCreate(
                            to_store_id=store_id,
                            description="Delivery",
                        ),
                        current_user=self.manager,
                    )

        self.assertEqual(self.db.query(Order).count(), 0)

    def test_regular_order_rejects_inactive_assigned_store(self):
        self.manager.store_id = self.inactive_store.id
        self.db.flush()

        with self.assertRaises(ValueError):
            OrderService.create_order(
                db=self.db,
                order=OrderCreate(
                    to_store_id=self.source.id,
                    description="Delivery",
                ),
                current_user=self.manager,
            )
        self.assertEqual(self.db.query(Order).count(), 0)

    def test_explicit_route_rejects_inactive_or_excluded_source(self):
        for source_id in (self.inactive_store.id, self.excluded_id_store.id):
            with self.subTest(source_id=source_id):
                with self.assertRaises(ValueError):
                    OrderService.create_order_with_stores(
                        db=self.db,
                        current_user=self.manager,
                        from_store_id=source_id,
                        to_store_id=self.destination.id,
                        description="Product transfer",
                    )

        self.assertEqual(self.db.query(Order).count(), 0)

    def test_valid_active_store_route_still_creates_orders(self):
        regular_order = OrderService.create_order(
            db=self.db,
            order=OrderCreate(
                to_store_id=self.source.id,
                description="Regular delivery",
            ),
            current_user=self.manager,
        )
        product_order = OrderService.create_order_with_stores(
            db=self.db,
            current_user=self.manager,
            from_store_id=self.source.id,
            to_store_id=self.destination.id,
            description="Product transfer",
        )

        self.assertEqual(regular_order.from_store_id, self.destination.id)
        self.assertEqual(product_order.from_store_id, self.source.id)
        self.assertEqual(product_order.to_store_id, self.destination.id)
        self.assertEqual(self.db.query(Order).count(), 2)


if __name__ == "__main__":
    unittest.main()
