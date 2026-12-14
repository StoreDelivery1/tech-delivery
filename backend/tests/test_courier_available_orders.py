import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.bot.utils.order_formatter import format_order
from app.database.base import Base
from app.models.order import Order, OrderPriority, OrderStatus
from app.models.store import Store, StoreNetwork
from app.models.user import CourierAvailability, User, UserRole, UserStatus
from app.schemas.order import ManagerOrderCreate
from app.services.courier_service import CourierService
from app.services.order_service import OrderService


class TestCourierAvailableOrders(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

        self.requester_store = self._create_store("Requester Store")
        self.source_store = self._create_store("Source Store")
        self.manager = User(
            telegram_id=1001,
            username="manager",
            full_name="Store Manager",
            role=UserRole.SENIOR_SELLER,
            status=UserStatus.ACTIVE,
            store_id=self.requester_store.id,
        )
        self.db.add(self.manager)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_store(self, name: str) -> Store:
        store = Store(
            id=100 if name == "Requester Store" else 101,
            name=name,
            address=f"{name} address",
            city="Lviv",
            latitude=49.0,
            longitude=24.0,
            network=StoreNetwork.APPLE_ROOM,
        )
        self.db.add(store)
        self.db.flush()
        return store

    def test_regular_and_product_orders_share_courier_available_list_and_format(self):
        regular_order = OrderService.create_order(
            db=self.db,
            order=ManagerOrderCreate(
                to_store_id=self.source_store.id,
                description="Regular shipment item",
            ),
            current_user=self.manager,
        )
        product_order = OrderService.create_order_with_stores(
            db=self.db,
            current_user=self.manager,
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            description="iPhone 17 Pro Max 256GB — 1 шт.",
        )
        unavailable_order = Order(
            number="NON-WAITING-ORDER",
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            created_by=self.manager.id,
            description="Already assigned shipment",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.ACCEPTED,
        )
        self.db.add(unavailable_order)
        self.db.commit()

        open_orders = CourierService.get_open_orders(self.db)
        open_order_ids = {order.id for order in open_orders}

        self.assertEqual(
            open_order_ids,
            {regular_order.id, product_order.id},
        )
        self.assertEqual(product_order.from_store_id, self.source_store.id)
        self.assertEqual(product_order.to_store_id, self.requester_store.id)
        self.assertEqual(product_order.status, OrderStatus.WAITING_FOR_COURIER)
        self.assertNotIn(unavailable_order.id, open_order_ids)

        regular_format = format_order(regular_order)
        product_format = format_order(product_order)
        for formatted_order in (regular_format, product_format):
            self.assertIn("<b>Звідки:</b>", formatted_order)
            self.assertIn("<b>Куди:</b>", formatted_order)
            self.assertNotIn("Замовлення товару", formatted_order)
        self.assertIn("iPhone 17 Pro Max 256GB — 1 шт.", product_format)
        normalized_regular = regular_format.replace(regular_order.number, "<number>").replace(
            regular_order.description,
            "<description>",
        )
        normalized_product = product_format.replace(product_order.number, "<number>").replace(
            product_order.description,
            "<description>",
        )
        regular_sections = [
            line.split(":", 1)[0]
            for line in normalized_regular.splitlines()
            if "</b>:" in line
        ]
        product_sections = [
            line.split(":", 1)[0]
            for line in normalized_product.splitlines()
            if "</b>:" in line
        ]
        self.assertEqual(regular_sections, product_sections)
        self.assertIn(self.source_store.name, product_format)
        self.assertIn(self.requester_store.name, product_format)

    def test_courier_can_decline_accepted_or_picked_up_order_for_reacceptance(self):
        first_courier = self._create_courier("First Courier", CourierAvailability.BUSY)
        other_courier = self._create_courier("Other Courier", CourierAvailability.AVAILABLE)

        for index, status in enumerate((OrderStatus.ACCEPTED, OrderStatus.PICKED_UP)):
            order = Order(
                number=f"DECLINE-{index}",
                from_store_id=self.source_store.id,
                to_store_id=self.requester_store.id,
                created_by=self.manager.id,
                courier_id=first_courier.id,
                description=f"Declinable order {index}",
                priority=OrderPriority.NORMAL,
                status=status,
            )
            self.db.add(order)
            self.db.commit()

            declined = CourierService.decline_order(
                self.db,
                order.id,
                first_courier.id,
            )

            self.assertEqual(declined.status, OrderStatus.WAITING_FOR_COURIER)
            self.assertIsNone(declined.courier_id)
            self.assertIsNone(declined.accepted_at)
            self.assertIsNone(declined.picked_up_at)
            self.assertNotIn(
                declined,
                CourierService.get_orders(self.db, first_courier.id),
            )
            self.assertIn(declined, CourierService.get_open_orders(self.db))

            with self.assertRaisesRegex(ValueError, "belongs to another courier"):
                CourierService.change_status(
                    self.db,
                    order.id,
                    first_courier.id,
                    OrderStatus.PICKED_UP,
                )

            accepted = CourierService.accept_order(
                self.db,
                order.id,
                other_courier.id,
            )
            self.assertEqual(accepted.status, OrderStatus.ACCEPTED)
            self.assertEqual(accepted.courier_id, other_courier.id)

            with self.assertRaisesRegex(ValueError, "belongs to another courier"):
                CourierService.change_status(
                    self.db,
                    order.id,
                    first_courier.id,
                    OrderStatus.PICKED_UP,
                )

        self.assertEqual(
            first_courier.availability,
            CourierAvailability.AVAILABLE,
        )

    def test_declining_keeps_courier_busy_when_another_active_order_remains(self):
        courier = self._create_courier("Busy Courier", CourierAvailability.AVAILABLE)
        declinable_order = Order(
            number="DECLINE-WITH-OTHER-ACTIVE",
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            created_by=self.manager.id,
            courier_id=courier.id,
            description="Order to decline",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.PICKED_UP,
        )
        remaining_order = Order(
            number="REMAINING-ACTIVE",
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            created_by=self.manager.id,
            courier_id=courier.id,
            description="Order that remains assigned",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.DELIVERING,
        )
        self.db.add_all([declinable_order, remaining_order])
        self.db.commit()

        CourierService.decline_order(self.db, declinable_order.id, courier.id)

        self.db.refresh(courier)
        self.db.refresh(remaining_order)
        self.assertEqual(courier.availability, CourierAvailability.BUSY)
        self.assertEqual(remaining_order.status, OrderStatus.DELIVERING)
        self.assertEqual(remaining_order.courier_id, courier.id)

    def test_api_assignment_uses_same_acceptance_and_availability_transition(self):
        courier = self._create_courier("API Courier", CourierAvailability.AVAILABLE)
        order = Order(
            number="API-ASSIGNMENT",
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            created_by=self.manager.id,
            description="Order assigned through API",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.WAITING_FOR_COURIER,
        )
        self.db.add(order)
        self.db.commit()

        accepted = OrderService.assign_courier(self.db, order.id, courier.id)

        self.db.refresh(courier)
        self.assertEqual(accepted.status, OrderStatus.ACCEPTED)
        self.assertEqual(accepted.courier_id, courier.id)
        self.assertEqual(courier.availability, CourierAvailability.BUSY)

    def test_decline_rejects_other_couriers_repeated_clicks_and_other_statuses(self):
        courier = self._create_courier("Assigned Courier", CourierAvailability.BUSY)
        other_courier = self._create_courier(
            "Different Courier",
            CourierAvailability.AVAILABLE,
        )
        order = Order(
            number="DECLINE-OWNERSHIP",
            from_store_id=self.source_store.id,
            to_store_id=self.requester_store.id,
            created_by=self.manager.id,
            courier_id=courier.id,
            description="Owned order",
            priority=OrderPriority.NORMAL,
            status=OrderStatus.ACCEPTED,
        )
        self.db.add(order)
        self.db.commit()

        with self.assertRaisesRegex(ValueError, "belongs to another courier"):
            CourierService.decline_order(self.db, order.id, other_courier.id)
        self.assertEqual(order.status, OrderStatus.ACCEPTED)
        self.assertEqual(order.courier_id, courier.id)

        CourierService.decline_order(self.db, order.id, courier.id)
        with self.assertRaises(ValueError):
            CourierService.decline_order(self.db, order.id, courier.id)

        for index, status in enumerate(
            status
            for status in OrderStatus
            if status not in (OrderStatus.ACCEPTED, OrderStatus.PICKED_UP, OrderStatus.DELIVERING)
        ):
            other_order = Order(
                number=f"NON-DECLINEABLE-{index}",
                from_store_id=self.source_store.id,
                to_store_id=self.requester_store.id,
                created_by=self.manager.id,
                courier_id=courier.id,
                description=f"Order in {status.value}",
                priority=OrderPriority.NORMAL,
                status=status,
            )
            self.db.add(other_order)
            self.db.commit()
            with self.subTest(status=status):
                with self.assertRaisesRegex(ValueError, "current status"):
                    CourierService.decline_order(
                        self.db,
                        other_order.id,
                        courier.id,
                    )

    def _create_courier(
        self,
        name: str,
        availability: CourierAvailability,
    ) -> User:
        courier = User(
            telegram_id=2000 + self.db.query(User).count(),
            full_name=name,
            role=UserRole.COURIER,
            status=UserStatus.ACTIVE,
            availability=availability,
        )
        self.db.add(courier)
        self.db.commit()
        return courier


if __name__ == "__main__":
    unittest.main()
