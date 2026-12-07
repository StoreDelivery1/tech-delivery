from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bot.utils.store_formatter import format_store_name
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
                "network": store.network.value,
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
    def list_couriers(db: Session) -> list[dict]:
        couriers = (
            db.query(User)
            .filter(User.role == UserRole.COURIER)
            .order_by(User.full_name)
            .all()
        )
        return [
            {
                "id": c.id,
                "full_name": c.full_name,
                "status": c.status,
                "availability": c.availability,
                "username": c.username,
                "telegram_linked": c.telegram_id is not None,
                "last_login_at": c.last_login_at,
            }
            for c in couriers
        ]
