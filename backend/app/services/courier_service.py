from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.order import DELIVERED_STATUSES, FINISHED_STATUSES, Order, OrderStatus
from app.models.store import Store
from app.models.user import User, UserRole, CourierAvailability
from app.services.order_number_service import OrderNumberService
from app.services.order_status_service import OrderStatusService


# Warehouses where a courier can leave goods that are already picked up.
# key -> (button label, store name in the database)
WAREHOUSES = {
    "LGO": ("ЛГО", "ЛГО"),
    "SHEVSKA": ("Шевська", "ШЕВСЬКА"),
}
LEAVE_AT_WAREHOUSE_STATUSES = (OrderStatus.PICKED_UP, OrderStatus.DELIVERING)

BREAK_DURATION = timedelta(minutes=60)
BREAK_WARNING_BEFORE_END = timedelta(minutes=10)
ACTIVE_ORDER_STATUSES = (OrderStatus.ACCEPTED, OrderStatus.PICKED_UP, OrderStatus.DELIVERING)


class CourierService:

    @staticmethod
    def get_profile(
        db: Session,
        user_id: int,
    ) -> User:

        user = db.get(User, user_id)

        if user is None:
            raise ValueError("Courier not found")

        if user.role != UserRole.COURIER:
            raise ValueError("User is not a courier")

        return user

    @staticmethod
    def get_open_orders(
        db: Session,
    ) -> list[Order]:

        return (
            db.query(Order)
            .filter(
                Order.status == OrderStatus.WAITING_FOR_COURIER,
            )
            .order_by(Order.created_at)
            .all()
        )

    @staticmethod
    def get_orders(
        db: Session,
        user_id: int,
    ) -> list[Order]:

        CourierService.get_profile(
            db,
            user_id,
        )

        return (
            db.query(Order)
            .filter(
                Order.courier_id == user_id,
                Order.status.in_(
                    [
                        OrderStatus.ACCEPTED,
                        OrderStatus.PICKED_UP,
                        OrderStatus.DELIVERING,
                    ]
                ),
            )
            .order_by(Order.id.desc())
            .all()
        )

    @staticmethod
    def accept_order(
        db: Session,
        order_id: int,
        courier_id: int,
    ) -> Order:

        courier = CourierService.get_profile(
            db,
            courier_id,
        )

        order = CourierService._get_order_for_update(db, order_id)
        courier = CourierService._get_courier_for_update(db, courier_id)

        if courier.availability == CourierAvailability.ON_BREAK:
            raise ValueError(
                "Ви на обіді. Натисніть «✅ Повернутися з обіду», щоб приймати заявки."
            )

        order = OrderStatusService.accept(
            db=db,
            order=order,
            courier=courier,
            commit=False,
        )

        if courier.availability == CourierAvailability.AVAILABLE:
            courier.availability = CourierAvailability.BUSY

        db.commit()
        db.refresh(order)
        return OrderStatusService._ensure_order_loaded(db, order)

    @staticmethod
    def start_shift(db: Session, courier_id: int) -> User:
        """Start shift: OFFLINE → AVAILABLE."""
        courier = CourierService.get_profile(db, courier_id)

        if courier.availability == CourierAvailability.AVAILABLE:
            raise ValueError("Зміна вже розпочата")
        if courier.availability == CourierAvailability.ON_BREAK:
            raise ValueError("Ви на обіді. Натисніть «✅ Повернутися з обіду».")

        courier.availability = CourierAvailability.AVAILABLE
        db.commit()
        db.refresh(courier)
        return courier

    @staticmethod
    def end_shift(db: Session, courier_id: int) -> User:
        """End shift: AVAILABLE → OFFLINE. Fails if courier has active orders."""
        courier = CourierService.get_profile(db, courier_id)

        if courier.availability == CourierAvailability.OFFLINE:
            raise ValueError("Зміна вже завершена")

        # Check for active orders
        active_orders = (
            db.query(Order)
            .filter(
                Order.courier_id == courier_id,
                Order.status.in_([
                    OrderStatus.ACCEPTED,
                    OrderStatus.PICKED_UP,
                    OrderStatus.DELIVERING,
                ]),
            )
            .count()
        )

        if active_orders > 0:
            raise ValueError(
                "Неможливо завершити зміну. Спочатку завершіть активну доставку."
            )

        courier.availability = CourierAvailability.OFFLINE
        CourierService._clear_break(courier)
        db.commit()
        db.refresh(courier)
        return courier

    # ── Fast courier flow ─────────────────────────────────────────────────

    @staticmethod
    def pick_up_and_go(db: Session, order_id: int, courier_id: int) -> Order:
        """One tap «Забрав товар»: ACCEPTED → PICKED_UP → DELIVERING."""
        order = CourierService.change_status(db, order_id, courier_id, OrderStatus.PICKED_UP)
        return CourierService.change_status(db, order.id, courier_id, OrderStatus.DELIVERING)

    @staticmethod
    def hand_over(db: Session, order_id: int, courier_id: int) -> Order:
        """«Передано магазину»; also works for orders left in the old PICKED_UP step."""
        order = CourierService._get_order_for_update(db, order_id)
        if order.courier_id == courier_id and order.status == OrderStatus.PICKED_UP:
            CourierService.change_status(db, order_id, courier_id, OrderStatus.DELIVERING)
        return CourierService.change_status(db, order_id, courier_id, OrderStatus.AWAITING_CONFIRMATION)

    @staticmethod
    def orders_to_pick_up(db: Session, courier_id: int, from_store_id: int) -> list[Order]:
        return (
            db.query(Order)
            .filter(
                Order.courier_id == courier_id,
                Order.from_store_id == from_store_id,
                Order.status == OrderStatus.ACCEPTED,
            )
            .order_by(Order.id)
            .all()
        )

    @staticmethod
    def orders_to_hand_over(db: Session, courier_id: int, to_store_id: int) -> list[Order]:
        return (
            db.query(Order)
            .filter(
                Order.courier_id == courier_id,
                Order.to_store_id == to_store_id,
                Order.status.in_([OrderStatus.PICKED_UP, OrderStatus.DELIVERING]),
            )
            .order_by(Order.id)
            .all()
        )

    @staticmethod
    def batch_groups(orders: list[Order]) -> tuple[dict[int, list[Order]], dict[int, list[Order]]]:
        """Groups of 2+ orders: to pick up from one store / to hand over to one store."""
        pickup: dict[int, list[Order]] = {}
        handover: dict[int, list[Order]] = {}
        for order in orders:
            if order.status == OrderStatus.ACCEPTED:
                pickup.setdefault(order.from_store_id, []).append(order)
            elif order.status in (OrderStatus.PICKED_UP, OrderStatus.DELIVERING):
                handover.setdefault(order.to_store_id, []).append(order)
        return (
            {k: v for k, v in pickup.items() if len(v) >= 2},
            {k: v for k, v in handover.items() if len(v) >= 2},
        )

    # ── Lunch break ────────────────────────────────────────────────────────

    @staticmethod
    def _clear_break(courier: User) -> None:
        courier.break_started_at = None
        courier.break_warning_sent = False

    @staticmethod
    def break_ends_at(courier: User) -> datetime | None:
        if courier.break_started_at is None:
            return None
        return courier.break_started_at + BREAK_DURATION

    @staticmethod
    def start_break(db: Session, courier_id: int, now: datetime | None = None) -> User:
        """AVAILABLE → ON_BREAK for one hour. New orders are not offered meanwhile."""
        courier = CourierService._get_courier_for_update(db, courier_id)
        if courier.availability == CourierAvailability.ON_BREAK:
            raise ValueError("Ви вже на обіді.")
        if courier.availability == CourierAvailability.OFFLINE:
            raise ValueError("Спершу почніть зміну.")
        active = (
            db.query(Order)
            .filter(Order.courier_id == courier_id, Order.status.in_(ACTIVE_ORDER_STATUSES))
            .count()
        )
        if active > 0:
            raise ValueError("Спершу завершіть активні замовлення, а потім ідіть на обід.")
        courier.availability = CourierAvailability.ON_BREAK
        courier.break_started_at = now or datetime.utcnow()
        courier.break_warning_sent = False
        db.commit()
        db.refresh(courier)
        return courier

    @staticmethod
    def end_break(db: Session, courier_id: int) -> User:
        """ON_BREAK → AVAILABLE (early return or automatic end)."""
        courier = CourierService._get_courier_for_update(db, courier_id)
        if courier.availability != CourierAvailability.ON_BREAK:
            raise ValueError("Ви зараз не на обіді.")
        courier.availability = CourierAvailability.AVAILABLE
        CourierService._clear_break(courier)
        db.commit()
        db.refresh(courier)
        return courier

    @staticmethod
    def due_break_warnings(db: Session, now: datetime | None = None) -> list[User]:
        """Couriers whose break ends within 10 minutes; marks the reminder as sent."""
        now = now or datetime.utcnow()
        threshold = now - (BREAK_DURATION - BREAK_WARNING_BEFORE_END)
        couriers = (
            db.query(User)
            .filter(
                User.role == UserRole.COURIER,
                User.availability == CourierAvailability.ON_BREAK,
                User.break_started_at.isnot(None),
                User.break_started_at <= threshold,
                User.break_started_at > now - BREAK_DURATION,
                User.break_warning_sent.is_(False),
            )
            .with_for_update()
            .all()
        )
        for courier in couriers:
            courier.break_warning_sent = True
        db.commit()
        return couriers

    @staticmethod
    def expire_breaks(db: Session, now: datetime | None = None) -> list[User]:
        """Return couriers to AVAILABLE once their hour is over."""
        now = now or datetime.utcnow()
        couriers = (
            db.query(User)
            .filter(
                User.role == UserRole.COURIER,
                User.availability == CourierAvailability.ON_BREAK,
                User.break_started_at.isnot(None),
                User.break_started_at <= now - BREAK_DURATION,
            )
            .with_for_update()
            .all()
        )
        for courier in couriers:
            courier.availability = CourierAvailability.AVAILABLE
            CourierService._clear_break(courier)
        db.commit()
        return couriers

    @staticmethod
    def set_busy(db: Session, courier_id: int) -> User:
        """Set courier to BUSY (internal use only)."""
        courier = CourierService._get_courier_for_update(db, courier_id)
        courier.availability = CourierAvailability.BUSY
        db.commit()
        db.refresh(courier)
        return courier

    @staticmethod
    def set_available(db: Session, courier_id: int) -> User:
        """Set courier to AVAILABLE. Called after order delivery if shift is ongoing."""
        courier = CourierService._get_courier_for_update(db, courier_id)

        # Only set AVAILABLE if courier is currently BUSY and has no other active orders
        if courier.availability == CourierAvailability.BUSY:
            active_orders = (
                db.query(Order)
                .filter(
                    Order.courier_id == courier_id,
                    Order.status.in_([
                        OrderStatus.ACCEPTED,
                        OrderStatus.PICKED_UP,
                        OrderStatus.DELIVERING,
                    ]),
                )
                .count()
            )
            if active_orders == 0:
                courier.availability = CourierAvailability.AVAILABLE
                db.commit()

        db.refresh(courier)
        return courier

    @staticmethod
    def change_status(
        db: Session,
        order_id: int,
        courier_id: int,
        new_status: OrderStatus,
    ) -> Order:

        CourierService.get_profile(
            db,
            courier_id,
        )

        order = CourierService._get_order_for_update(db, order_id)

        if order.courier_id != courier_id:
            raise ValueError(
                "This order belongs to another courier."
            )

        if new_status == OrderStatus.PICKED_UP:
            return OrderStatusService.pickup(
                db,
                order,
            )

        if new_status == OrderStatus.DELIVERING:
            return OrderStatusService.start_delivery(
                db,
                order,
            )

        if new_status == OrderStatus.AWAITING_CONFIRMATION:
            order = OrderStatusService.mark_awaiting_confirmation(
                db,
                order,
            )
            # Courier is free after goods are transferred to destination store.
            CourierService.set_available(db, courier_id)
            return order

        if new_status == OrderStatus.DELIVERED:
            order = OrderStatusService.deliver(
                db,
                order,
            )
            # Auto-transition: BUSY → AVAILABLE (if no other active orders)
            CourierService.set_available(db, courier_id)
            return order

        raise ValueError("Invalid status.")

    @staticmethod
    def decline_order(
        db: Session,
        order_id: int,
        courier_id: int,
    ) -> Order:
        order = CourierService.get_declineable_order(db, order_id, courier_id)
        order.courier_id = None
        order.status = OrderStatus.WAITING_FOR_COURIER
        order.accepted_at = None
        order.picked_up_at = None

        courier = CourierService._get_courier_for_update(db, courier_id)

        active_orders = (
            db.query(Order)
            .filter(
                Order.courier_id == courier_id,
                Order.status.in_(
                    [
                        OrderStatus.ACCEPTED,
                        OrderStatus.PICKED_UP,
                        OrderStatus.DELIVERING,
                    ]
                ),
            )
            .count()
        )
        if active_orders > 0 and courier.availability == CourierAvailability.AVAILABLE:
            courier.availability = CourierAvailability.BUSY
        elif active_orders == 0 and courier.availability == CourierAvailability.BUSY:
            courier.availability = CourierAvailability.AVAILABLE

        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def get_declineable_order(
        db: Session,
        order_id: int,
        courier_id: int,
    ) -> Order:
        CourierService.get_profile(db, courier_id)
        order = CourierService._get_order_for_update(db, order_id)

        if order.courier_id != courier_id:
            raise ValueError("This order belongs to another courier.")

        if order.status not in (OrderStatus.ACCEPTED, OrderStatus.PICKED_UP, OrderStatus.DELIVERING):
            raise ValueError("Order cannot be declined in its current status.")

        return order

    @staticmethod
    def get_warehouse_store(db: Session, warehouse_key: str) -> Store:
        if warehouse_key not in WAREHOUSES:
            raise ValueError("Невідомий склад.")
        _, store_name = WAREHOUSES[warehouse_key]
        store = (
            db.query(Store)
            .filter(Store.name == store_name, Store.is_active.is_(True))
            .first()
        )
        if store is None:
            raise ValueError(f"Склад «{store_name}» не знайдено.")
        return store

    @staticmethod
    def get_leaveable_order(db: Session, order_id: int, courier_id: int) -> Order:
        CourierService.get_profile(db, courier_id)
        order = CourierService._get_order_for_update(db, order_id)
        if order.courier_id != courier_id:
            raise ValueError("This order belongs to another courier.")
        if order.status not in LEAVE_AT_WAREHOUSE_STATUSES:
            raise ValueError("Залишити товар на складі можна лише після того, як ви його забрали.")
        return order

    @staticmethod
    def available_warehouses_for(db: Session, order: Order) -> list[tuple[str, str]]:
        """Warehouses the courier may choose for this order (not its destination)."""
        options = []
        for key, (label, _) in WAREHOUSES.items():
            try:
                store = CourierService.get_warehouse_store(db, key)
            except ValueError:
                continue
            if store.id != order.to_store_id:
                options.append((key, label))
        return options

    @staticmethod
    def leave_at_warehouse(
        db: Session,
        order_id: int,
        courier_id: int,
        warehouse_key: str,
    ) -> tuple[Order, Order]:
        """Complete the courier's order at a warehouse and create a follow-up order
        from that warehouse to the original destination store."""
        order = CourierService.get_leaveable_order(db, order_id, courier_id)
        warehouse = CourierService.get_warehouse_store(db, warehouse_key)
        if warehouse.id == order.to_store_id:
            raise ValueError("Товар і так везеться на цей склад — натисніть «Передано магазину».")

        now = datetime.now()
        note = f"Залишено кур'єром на складі {warehouse.name}."
        order.status = OrderStatus.COMPLETED
        order.delivered_at = now
        order.confirmed_at = now
        order.manager_comment = (
            f"{order.manager_comment}\n{note}" if order.manager_comment else note
        )

        follow_up_comment = f"Товар залишено на складі {warehouse.name} (замовлення №{order.number})."
        new_order = Order(
            number=OrderNumberService.generate(db),
            from_store_id=warehouse.id,
            to_store_id=order.to_store_id,
            created_by=order.created_by,
            description=order.description,
            size=order.size,
            priority=order.priority,
            manager_comment=follow_up_comment,
            status=OrderStatus.WAITING_FOR_COURIER,
        )
        db.add(new_order)

        courier = CourierService._get_courier_for_update(db, courier_id)
        db.flush()
        active_orders = (
            db.query(Order)
            .filter(
                Order.courier_id == courier_id,
                Order.status.in_(
                    [OrderStatus.ACCEPTED, OrderStatus.PICKED_UP, OrderStatus.DELIVERING]
                ),
            )
            .count()
        )
        if active_orders == 0 and courier.availability == CourierAvailability.BUSY:
            courier.availability = CourierAvailability.AVAILABLE

        db.commit()
        db.refresh(order)
        db.refresh(new_order)
        return order, new_order

    @staticmethod
    def _get_order_for_update(db: Session, order_id: int) -> Order:
        order = (
            db.query(Order)
            .filter(Order.id == order_id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if order is None:
            raise ValueError("Order not found.")
        return order

    @staticmethod
    def _get_courier_for_update(db: Session, courier_id: int) -> User:
        courier = (
            db.query(User)
            .filter(User.id == courier_id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if courier is None:
            raise ValueError("Courier not found")
        if courier.role != UserRole.COURIER:
            raise ValueError("User is not a courier")
        return courier

    @staticmethod
    def get_statistics(
        db: Session,
        user_id: int,
    ) -> dict:

        CourierService.get_profile(
            db,
            user_id,
        )

        total_orders = (
            db.query(Order)
            .filter(Order.courier_id == user_id)
            .count()
        )

        active_orders = (
            db.query(Order)
            .filter(
                Order.courier_id == user_id,
                Order.status.notin_(FINISHED_STATUSES),
            )
            .count()
        )

        delivered_orders = (
            db.query(Order)
            .filter(
                Order.courier_id == user_id,
                Order.status.in_(DELIVERED_STATUSES),
            )
            .count()
        )

        return {
            "total_orders": total_orders,
            "active_orders": active_orders,
            "delivered_orders": delivered_orders,
        }

    @staticmethod
    def update_online_status(
        db: Session,
        user_id: int,
        is_online: bool,
    ) -> User:

        user = CourierService.get_profile(
            db,
            user_id,
        )

        user.is_online = is_online
        user.last_seen = datetime.now()

        db.commit()
        db.refresh(user)

        return user