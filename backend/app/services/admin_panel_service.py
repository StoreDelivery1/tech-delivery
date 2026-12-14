from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bot.utils.store_formatter import format_store_name, is_warehouse
from app.models.order import Order, OrderPriority, OrderSize, OrderStatus
from app.models.store import Store
from app.models.user import (
    STORE_MANAGEMENT_ROLES,
    STORE_ROLE_LABELS,
    User,
    UserRole,
    UserStatus,
)
from app.services.activation_service import ActivationService
from app.services.store_service import StoreService


class AdminPanelService:
    """Business logic behind the admin Mini App."""

    @staticmethod
    def stores(db: Session) -> list[dict]:
        return [
            {
                "id": store.id,
                "name": store.name,
                "display_name": format_store_name(store),
                "network": "WAREHOUSE" if is_warehouse(store) else store.network.value,
            }
            for store in StoreService.get_stores(db)
        ]

    @staticmethod
    def staff_to_dict(user: User, with_code: bool = False) -> dict:
        data = {
            "id": user.id,
            "full_name": user.full_name,
            "role": user.role,
            "role_label": STORE_ROLE_LABELS.get(user.role, user.role.value),
            "status": user.status,
            "store_id": user.store_id,
            "store_name": format_store_name(user.store) if user.store else None,
            "username": user.username,
            "telegram_linked": user.telegram_id is not None,
            "last_login_at": user.last_login_at,
        }
        if with_code:
            data["activation_code"] = user.activation_code
            data["activation_code_expires_at"] = user.activation_code_expires_at
        return data

    @staticmethod
    def list_staff(
        db: Session,
        role: UserRole | None = None,
        store_id: int | None = None,
        query: str | None = None,
        status: UserStatus | None = None,
    ) -> list[User]:
        q = db.query(User).filter(User.role.in_(STORE_MANAGEMENT_ROLES))
        if role is not None:
            if role not in STORE_MANAGEMENT_ROLES:
                raise ValueError("Unsupported store role")
            q = q.filter(User.role == role)
        if store_id is not None:
            q = q.filter(User.store_id == store_id)
        if status is not None:
            q = q.filter(User.status == status)
        if query:
            q = q.filter(func.lower(User.full_name).contains(query.strip().lower()))
        return q.order_by(User.full_name).all()

    @staticmethod
    def get_staff(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if user is None or user.role not in STORE_MANAGEMENT_ROLES:
            raise LookupError("Staff member not found")
        return user

    @staticmethod
    def create_staff(db: Session, full_name: str, role: UserRole, store_id: int) -> User:
        if role not in STORE_MANAGEMENT_ROLES:
            raise ValueError("Unsupported store role")
        StoreService.get_active_store(db, store_id)
        user = User(
            full_name=full_name.strip(),
            role=role,
            status=UserStatus.ACTIVE,
            store_id=store_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return ActivationService.assign_activation_code(db, user)

    @staticmethod
    def update_staff(
        db: Session,
        user_id: int,
        full_name: str | None = None,
        role: UserRole | None = None,
        store_id: int | None = None,
    ) -> User:
        user = AdminPanelService.get_staff(db, user_id)
        if role is not None:
            if role not in STORE_MANAGEMENT_ROLES:
                raise ValueError("Unsupported store role")
            user.role = role
        if store_id is not None:
            StoreService.get_active_store(db, store_id)
            user.store_id = store_id
        if full_name is not None:
            user.full_name = full_name.strip()
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def set_staff_status(db: Session, user_id: int, status: UserStatus) -> User:
        user = AdminPanelService.get_staff(db, user_id)
        user.status = status
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def reset_staff_telegram(db: Session, user_id: int) -> User:
        user = AdminPanelService.get_staff(db, user_id)
        user.telegram_id = None
        user.username = None
        db.commit()
        return ActivationService.assign_activation_code(db, user)

    @staticmethod
    def courier_to_dict(user: User, with_code: bool = False) -> dict:
        data = {
            "id": user.id,
            "full_name": user.full_name,
            "status": user.status,
            "availability": user.availability,
            "username": user.username,
            "telegram_linked": user.telegram_id is not None,
            "last_login_at": user.last_login_at,
        }
        if with_code:
            data["activation_code"] = user.activation_code
            data["activation_code_expires_at"] = user.activation_code_expires_at
        return data

    @staticmethod
    def list_couriers(db: Session) -> list[dict]:
        couriers = (
            db.query(User)
            .filter(User.role == UserRole.COURIER)
            .order_by(User.full_name)
            .all()
        )
        return [AdminPanelService.courier_to_dict(c) for c in couriers]

    @staticmethod
    def get_courier(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if user is None or user.role != UserRole.COURIER:
            raise LookupError("Courier not found")
        return user

    @staticmethod
    def create_courier(db: Session, full_name: str) -> User:
        user = User(
            full_name=full_name.strip(),
            role=UserRole.COURIER,
            status=UserStatus.ACTIVE,
            store_id=None,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return ActivationService.assign_activation_code(db, user)

    @staticmethod
    def set_courier_status(db: Session, user_id: int, status: UserStatus) -> User:
        user = AdminPanelService.get_courier(db, user_id)
        user.status = status
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def reset_courier_telegram(db: Session, user_id: int) -> User:
        user = AdminPanelService.get_courier(db, user_id)
        user.telegram_id = None
        user.username = None
        db.commit()
        return ActivationService.assign_activation_code(db, user)

    # ── Statistics ──────────────────────────────────────────────────────────

    STATS_PERIODS = ("today", "week", "month", "all")
    STATS_TIMEZONE = ZoneInfo("Europe/Kyiv")

    @staticmethod
    def _period_start_utc(period: str, now_utc: datetime) -> datetime | None:
        """Start of the period in Kyiv time, as naive UTC (how the DB stores times)."""
        if period == "all":
            return None
        local_now = now_utc.replace(tzinfo=timezone.utc).astimezone(AdminPanelService.STATS_TIMEZONE)
        local_midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        if period == "today":
            start = local_midnight
        elif period == "week":
            start = local_midnight - timedelta(days=local_midnight.weekday())
        elif period == "month":
            start = local_midnight.replace(day=1)
        else:
            raise ValueError("Unsupported period")
        return start.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _empty_counts() -> dict:
        return {"total": 0, "SMALL": 0, "MEDIUM": 0, "LARGE": 0, "NONE": 0}

    @staticmethod
    def courier_stats(db: Session, period: str = "today", now_utc: datetime | None = None) -> dict:
        if period not in AdminPanelService.STATS_PERIODS:
            raise ValueError("Unsupported period")
        now_utc = now_utc or datetime.utcnow()
        start = AdminPanelService._period_start_utc(period, now_utc)

        orders = (
            db.query(Order)
            .filter(
                Order.status.in_([OrderStatus.COMPLETED, OrderStatus.DELIVERED]),
                Order.courier_id.isnot(None),
            )
            .all()
        )

        couriers = {
            c.id: c
            for c in db.query(User).filter(User.role == UserRole.COURIER).all()
        }
        per_courier: dict[int, dict] = {cid: AdminPanelService._empty_counts() for cid in couriers}
        totals = AdminPanelService._empty_counts()

        for order in orders:
            finished_at = order.delivered_at or order.confirmed_at or order.created_at
            if start is not None and (finished_at is None or finished_at < start):
                continue
            size_key = order.size.value if isinstance(order.size, OrderSize) else "NONE"
            bucket = per_courier.setdefault(order.courier_id, AdminPanelService._empty_counts())
            for counts in (bucket, totals):
                counts["total"] += 1
                counts[size_key] += 1

        rows = []
        for courier_id, counts in per_courier.items():
            courier = couriers.get(courier_id)
            rows.append(
                {
                    "courier_id": courier_id,
                    "full_name": courier.full_name if courier else f"Кур'єр #{courier_id}",
                    **counts,
                }
            )
        rows.sort(key=lambda r: (-r["total"], r["full_name"].lower()))
        return {"period": period, "totals": totals, "couriers": rows}


    # ── Orders ──────────────────────────────────────────────────────────────

    ORDER_GROUPS = {
        "waiting": (OrderStatus.WAITING_FOR_COURIER,),
        "in_progress": (OrderStatus.ACCEPTED, OrderStatus.PICKED_UP, OrderStatus.DELIVERING),
        "awaiting": (OrderStatus.AWAITING_CONFIRMATION, OrderStatus.DELIVERY_PROBLEM),
        "delivered": (OrderStatus.COMPLETED, OrderStatus.DELIVERED),
        "canceled": (OrderStatus.CANCELED,),
    }
    STATUS_LABELS = {
        OrderStatus.WAITING_FOR_COURIER: "Очікує кур'єра",
        OrderStatus.ACCEPTED: "Прийнято кур'єром",
        OrderStatus.PICKED_UP: "Товар забрано",
        OrderStatus.DELIVERING: "В дорозі",
        OrderStatus.AWAITING_CONFIRMATION: "Чекає підтвердження магазину",
        OrderStatus.DELIVERY_PROBLEM: "Проблема з доставкою",
        OrderStatus.COMPLETED: "Доставлено",
        OrderStatus.DELIVERED: "Доставлено",
        OrderStatus.CANCELED: "Скасовано",
    }
    SIZE_LABELS = {
        OrderSize.SMALL: "Мале",
        OrderSize.MEDIUM: "Середнє",
        OrderSize.LARGE: "Габарит",
    }
    ORDERS_LIMIT = 200

    @staticmethod
    def _group_of(status: OrderStatus) -> str:
        for name, statuses in AdminPanelService.ORDER_GROUPS.items():
            if status in statuses:
                return name
        return "other"

    @staticmethod
    def _urgency(order: Order, now_utc: datetime) -> tuple[bool, str | None, int]:
        """Same rules as the bot's «Термінові», limited to orders that are still open."""
        group = AdminPanelService._group_of(order.status)
        if group not in ("waiting", "in_progress"):
            return False, None, 0
        if order.priority == OrderPriority.HIGH:
            return True, "Висока пріоритетність", 100000
        if group == "waiting" and order.created_at:
            minutes = int((now_utc - order.created_at).total_seconds() // 60)
            if minutes > 20:
                return True, f"Чекає кур'єра {minutes} хв", 50000 + minutes
        if group == "in_progress" and order.accepted_at:
            minutes = int((now_utc - order.accepted_at).total_seconds() // 60)
            if minutes > 60:
                return True, f"Доставка триває {minutes} хв", minutes
        return False, None, 0

    @staticmethod
    def order_to_dict(order: Order, now_utc: datetime | None = None) -> dict:
        now_utc = now_utc or datetime.utcnow()
        urgent, reason, _ = AdminPanelService._urgency(order, now_utc)
        return {
            "id": order.id,
            "number": order.number,
            "status": order.status.value,
            "status_label": AdminPanelService.STATUS_LABELS.get(order.status, order.status.value),
            "group": AdminPanelService._group_of(order.status),
            "from_store": format_store_name(order.from_store),
            "to_store": format_store_name(order.to_store),
            "description": order.description,
            "size": order.size.value if order.size else None,
            "size_label": AdminPanelService.SIZE_LABELS.get(order.size, "Не вказано"),
            "priority": order.priority.value if order.priority else OrderPriority.NORMAL.value,
            "courier_name": order.courier.full_name if order.courier else None,
            "creator_name": order.creator.full_name if order.creator else None,
            "manager_comment": order.manager_comment,
            "created_at": order.created_at,
            "accepted_at": order.accepted_at,
            "picked_up_at": order.picked_up_at,
            "delivered_at": order.delivered_at,
            "confirmed_at": order.confirmed_at,
            "is_urgent": urgent,
            "urgent_reason": reason,
        }

    @staticmethod
    def order_summary(db: Session, now_utc: datetime | None = None) -> dict:
        now_utc = now_utc or datetime.utcnow()
        counts = {name: 0 for name in AdminPanelService.ORDER_GROUPS}
        counts["urgent"] = 0
        for order in db.query(Order).all():
            group = AdminPanelService._group_of(order.status)
            if group in counts:
                counts[group] += 1
            if AdminPanelService._urgency(order, now_utc)[0]:
                counts["urgent"] += 1
        return counts

    @staticmethod
    def list_orders(
        db: Session,
        group: str | None = None,
        query: str | None = None,
        now_utc: datetime | None = None,
    ) -> list[dict]:
        now_utc = now_utc or datetime.utcnow()
        q = db.query(Order)
        if query:
            q = q.filter(Order.number.contains(query.strip()))
        elif group and group != "urgent":
            if group not in AdminPanelService.ORDER_GROUPS:
                raise ValueError("Unsupported order group")
            q = q.filter(Order.status.in_(AdminPanelService.ORDER_GROUPS[group]))
        elif group is None:
            raise ValueError("Choose a group or search by number")

        orders = q.order_by(Order.created_at.desc()).limit(
            None if group == "urgent" else AdminPanelService.ORDERS_LIMIT
        ).all()
        if group == "urgent" and not query:
            scored = [(AdminPanelService._urgency(o, now_utc), o) for o in orders]
            orders = [o for (urgent, _, score), o in sorted(
                (s for s in scored if s[0][0]), key=lambda s: -s[0][2]
            )]
        return [AdminPanelService.order_to_dict(o, now_utc) for o in orders]

    @staticmethod
    def get_order(db: Session, order_id: int) -> dict:
        order = db.get(Order, order_id)
        if order is None:
            raise LookupError("Order not found")
        return AdminPanelService.order_to_dict(order)
