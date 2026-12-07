import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.base import Base
from app.models.order import Order, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import CourierAvailability, User, UserRole, UserStatus
from app.services.courier_service import CourierService


def _store(name: str) -> Store:
    return Store(
        name=name,
        address=name,
        city="Lviv",
        latitude=49.0,
        longitude=24.0,
        network=StoreNetwork.JABKO,
        is_active=True,
    )


class TestCourierLeaveAtWarehouse(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.source = _store("Source")
        self.dest = _store("Destination")
        self.lgo = _store("ЛГО")
        self.shevska = _store("ШЕВСЬКА")
        self.db.add_all([self.source, self.dest, self.lgo, self.shevska])
        self.db.flush()
        self.manager = User(
            full_name="Seller",
            role=UserRole.SELLER,
            status=UserStatus.ACTIVE,
            store_id=self.dest.id,
        )
        self.courier = User(
            full_name="Courier",
            role=UserRole.COURIER,
            status=UserStatus.ACTIVE,
            availability=CourierAvailability.BUSY,
            telegram_id=900,
        )
        self.other_courier = User(
            full_name="Other",
            role=UserRole.COURIER,
            status=UserStatus.ACTIVE,
            telegram_id=901,
        )
        self.db.add_all([self.manager, self.courier, self.other_courier])
        self.db.flush()
        self.order = self._order(OrderStatus.PICKED_UP, to_store=self.dest, number="2026-000001")
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _order(self, status, to_store, number):
        order = Order(
            number=number,
            from_store_id=self.source.id,
            to_store_id=to_store.id,
            created_by=self.manager.id,
            courier_id=self.courier.id,
            description="iPhone 15",
            status=status,
        )
        self.db.add(order)
        self.db.flush()
        return order

    def test_leaving_completes_order_and_creates_follow_up_from_warehouse(self):
        old, new = CourierService.leave_at_warehouse(
            self.db, self.order.id, self.courier.id, "LGO"
        )

        self.assertEqual(old.status, OrderStatus.COMPLETED)
        self.assertIsNotNone(old.confirmed_at)
        self.assertIn("ЛГО", old.manager_comment)
        self.assertEqual(new.status, OrderStatus.WAITING_FOR_COURIER)
        self.assertIsNone(new.courier_id)
        self.assertEqual(new.from_store_id, self.lgo.id)
        self.assertEqual(new.to_store_id, self.dest.id)
        self.assertEqual(new.created_by, self.manager.id)
        self.assertEqual(new.description, "iPhone 15")
        self.assertNotEqual(new.number, old.number)
        self.assertIn(new, CourierService.get_open_orders(self.db))
        self.db.refresh(self.courier)
        self.assertEqual(self.courier.availability, CourierAvailability.AVAILABLE)

    def test_leaving_works_while_delivering(self):
        self.order.status = OrderStatus.DELIVERING
        self.db.commit()
        _, new = CourierService.leave_at_warehouse(
            self.db, self.order.id, self.courier.id, "SHEVSKA"
        )
        self.assertEqual(new.from_store_id, self.shevska.id)

    def test_cannot_leave_before_pickup(self):
        self.order.status = OrderStatus.ACCEPTED
        self.db.commit()
        with self.assertRaises(ValueError):
            CourierService.leave_at_warehouse(self.db, self.order.id, self.courier.id, "LGO")

    def test_cannot_leave_another_couriers_order(self):
        with self.assertRaises(ValueError):
            CourierService.leave_at_warehouse(
                self.db, self.order.id, self.other_courier.id, "LGO"
            )

    def test_cannot_leave_at_destination_warehouse_and_it_is_not_offered(self):
        order = self._order(OrderStatus.PICKED_UP, to_store=self.lgo, number="2026-000002")
        self.db.commit()
        options = CourierService.available_warehouses_for(self.db, order)
        self.assertEqual([key for key, _ in options], ["SHEVSKA"])
        with self.assertRaises(ValueError):
            CourierService.leave_at_warehouse(self.db, order.id, self.courier.id, "LGO")

    def test_unknown_warehouse_is_rejected(self):
        with self.assertRaises(ValueError):
            CourierService.leave_at_warehouse(self.db, self.order.id, self.courier.id, "XXX")


if __name__ == "__main__":
    unittest.main()
