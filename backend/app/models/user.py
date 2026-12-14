import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    COURIER = "COURIER"
    SELLER = "SELLER"
    SENIOR_SELLER = "SENIOR_SELLER"
    DEPUTY_SENIOR_SELLER = "DEPUTY_SENIOR_SELLER"
    EXPERT = "EXPERT"
    EXPERT_PLUS = "EXPERT_PLUS"


STORE_MANAGEMENT_ROLES = (
    UserRole.SELLER,
    UserRole.SENIOR_SELLER,
    UserRole.DEPUTY_SENIOR_SELLER,
    UserRole.EXPERT,
    UserRole.EXPERT_PLUS,
)
STORE_STAFF_ROLES = STORE_MANAGEMENT_ROLES
STORE_ROLE_LABELS = {
    UserRole.SELLER: "Продавець-консультант",
    UserRole.SENIOR_SELLER: "Старший продавець",
    UserRole.DEPUTY_SENIOR_SELLER: "Заступник старшого продавця",
    UserRole.EXPERT: "Експерт",
    UserRole.EXPERT_PLUS: "Експерт+",
}


class UserStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class CourierAvailability(str, enum.Enum):
    OFFLINE = "OFFLINE"
    AVAILABLE = "AVAILABLE"
    BUSY = "BUSY"
    ON_BREAK = "ON_BREAK"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    telegram_id: Mapped[int | None] = mapped_column(
        BigInteger,
        unique=True,
        index=True,
        nullable=True,
    )

    activation_code: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        unique=True,
    )

    activation_code_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    username: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(255),
    )

    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            validate_strings=True,
        ),
        default=UserRole.COURIER,
    )

    status: Mapped[UserStatus] = mapped_column(
        Enum(
            UserStatus,
            native_enum=False,
            validate_strings=True,
        ),
        default=UserStatus.ACTIVE,
    )

    is_online: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    last_seen: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    availability: Mapped[CourierAvailability] = mapped_column(
        Enum(
            CourierAvailability,
            native_enum=False,
            validate_strings=True,
        ),
        default=CourierAvailability.OFFLINE,
    )

    # Courier lunch break: when it started and whether the 10-minute reminder was sent.
    break_started_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    break_warning_sent: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    store_id: Mapped[int | None] = mapped_column(
        ForeignKey("stores.id"),
        nullable=True,
    )

    store = relationship(
        "Store",
        back_populates="managers",
    )

    created_orders = relationship(
        "Order",
        foreign_keys="Order.created_by",
        back_populates="creator",
    )

    courier_orders = relationship(
        "Order",
        foreign_keys="Order.courier_id",
        back_populates="courier",
    )