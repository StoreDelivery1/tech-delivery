from datetime import datetime

from pydantic import BaseModel, Field

from app.models.user import CourierAvailability, UserRole, UserStatus


class PanelStore(BaseModel):
    id: int
    name: str
    display_name: str
    network: str


class PanelStaff(BaseModel):
    id: int
    full_name: str
    role: UserRole
    role_label: str
    status: UserStatus
    store_id: int | None
    store_name: str | None
    username: str | None
    telegram_linked: bool
    last_login_at: datetime | None


class PanelStaffWithCode(PanelStaff):
    activation_code: str | None
    activation_code_expires_at: datetime | None


class PanelStaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    role: UserRole
    store_id: int


class PanelStaffUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    role: UserRole | None = None
    store_id: int | None = None


class PanelCourier(BaseModel):
    id: int
    full_name: str
    status: UserStatus
    availability: CourierAvailability | None
    username: str | None
    telegram_linked: bool
    last_login_at: datetime | None


class PanelCourierWithCode(PanelCourier):
    activation_code: str | None
    activation_code_expires_at: datetime | None


class PanelCourierCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)


class PanelSizeCounts(BaseModel):
    total: int
    SMALL: int
    MEDIUM: int
    LARGE: int
    NONE: int


class PanelCourierStats(PanelSizeCounts):
    courier_id: int
    full_name: str


class PanelStats(BaseModel):
    period: str
    totals: PanelSizeCounts
    couriers: list[PanelCourierStats]


class PanelOrderSummary(BaseModel):
    waiting: int
    in_progress: int
    awaiting: int
    delivered: int
    canceled: int
    urgent: int


class PanelOrder(BaseModel):
    id: int
    number: str
    status: str
    status_label: str
    group: str
    from_store: str
    to_store: str
    description: str
    size: str | None
    size_label: str
    priority: str
    courier_name: str | None
    creator_name: str | None
    manager_comment: str | None
    created_at: datetime | None
    accepted_at: datetime | None
    picked_up_at: datetime | None
    delivered_at: datetime | None
    confirmed_at: datetime | None
    is_urgent: bool
    urgent_reason: str | None
