from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.permissions import admin_required
from app.dependencies import get_db
from app.models.user import User, UserRole, UserStatus
from app.schemas.admin_panel import (
    PanelCourier,
    PanelCourierCreate,
    PanelCourierWithCode,
    PanelOrder,
    PanelOrderSummary,
    PanelStats,
    PanelStaff,
    PanelStaffCreate,
    PanelStaffUpdate,
    PanelStaffWithCode,
    PanelStore,
)
from app.services.admin_panel_service import AdminPanelService

router = APIRouter(
    prefix="/admin/panel",
    tags=["Admin panel"],
)


def _handle(exc: Exception):
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=404, detail=str(exc))
    raise HTTPException(status_code=400, detail=str(exc))


@router.get("/stores", response_model=list[PanelStore])
def panel_stores(
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    return AdminPanelService.stores(db)


@router.get("/staff", response_model=list[PanelStaff])
def panel_staff(
    role: UserRole | None = None,
    store_id: int | None = None,
    q: str | None = None,
    status: UserStatus | None = None,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        users = AdminPanelService.list_staff(db, role, store_id, q, status)
    except ValueError as exc:
        _handle(exc)
    return [AdminPanelService.staff_to_dict(u) for u in users]


@router.get("/staff/{user_id}", response_model=PanelStaffWithCode)
def panel_staff_detail(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.get_staff(db, user_id)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user, with_code=True)


@router.post("/staff", response_model=PanelStaffWithCode, status_code=201)
def panel_create_staff(
    payload: PanelStaffCreate,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.create_staff(db, payload.full_name, payload.role, payload.store_id)
    except (ValueError, LookupError) as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user, with_code=True)


@router.patch("/staff/{user_id}", response_model=PanelStaff)
def panel_update_staff(
    user_id: int,
    payload: PanelStaffUpdate,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.update_staff(
            db, user_id, payload.full_name, payload.role, payload.store_id
        )
    except (ValueError, LookupError) as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user)


@router.post("/staff/{user_id}/deactivate", response_model=PanelStaff)
def panel_deactivate_staff(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.set_staff_status(db, user_id, UserStatus.INACTIVE)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user)


@router.post("/staff/{user_id}/activate", response_model=PanelStaff)
def panel_activate_staff(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.set_staff_status(db, user_id, UserStatus.ACTIVE)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user)


@router.post("/staff/{user_id}/reset-telegram", response_model=PanelStaffWithCode)
def panel_reset_staff_telegram(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.reset_staff_telegram(db, user_id)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.staff_to_dict(user, with_code=True)


@router.get("/couriers", response_model=list[PanelCourier])
def panel_couriers(
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    return AdminPanelService.list_couriers(db)


@router.post("/couriers", response_model=PanelCourierWithCode, status_code=201)
def panel_create_courier(
    payload: PanelCourierCreate,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    user = AdminPanelService.create_courier(db, payload.full_name)
    return AdminPanelService.courier_to_dict(user, with_code=True)


@router.get("/couriers/{user_id}", response_model=PanelCourierWithCode)
def panel_courier_detail(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.get_courier(db, user_id)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.courier_to_dict(user, with_code=True)


@router.post("/couriers/{user_id}/deactivate", response_model=PanelCourier)
def panel_deactivate_courier(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.set_courier_status(db, user_id, UserStatus.INACTIVE)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.courier_to_dict(user)


@router.post("/couriers/{user_id}/activate", response_model=PanelCourier)
def panel_activate_courier(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.set_courier_status(db, user_id, UserStatus.ACTIVE)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.courier_to_dict(user)


@router.post("/couriers/{user_id}/reset-telegram", response_model=PanelCourierWithCode)
def panel_reset_courier_telegram(
    user_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        user = AdminPanelService.reset_courier_telegram(db, user_id)
    except LookupError as exc:
        _handle(exc)
    return AdminPanelService.courier_to_dict(user, with_code=True)


@router.get("/stats", response_model=PanelStats)
def panel_stats(
    period: str = "today",
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        return AdminPanelService.courier_stats(db, period)
    except ValueError as exc:
        _handle(exc)


@router.get("/orders/summary", response_model=PanelOrderSummary)
def panel_orders_summary(
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    return AdminPanelService.order_summary(db)


@router.get("/orders", response_model=list[PanelOrder])
def panel_orders(
    group: str | None = None,
    q: str | None = None,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        return AdminPanelService.list_orders(db, group, q)
    except ValueError as exc:
        _handle(exc)


@router.get("/orders/{order_id}", response_model=PanelOrder)
def panel_order_detail(
    order_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        return AdminPanelService.get_order(db, order_id)
    except LookupError as exc:
        _handle(exc)
