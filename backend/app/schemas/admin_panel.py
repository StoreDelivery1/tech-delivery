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
