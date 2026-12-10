from aiogram.types import (
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.core.config import settings

ADMIN_PANEL_BUTTON = "🖥 Панель керування"
COURIER_BREAK_START = "🍽 Обід"
COURIER_BREAK_END = "✅ Повернутися з обіду"


def admin_main_menu() -> ReplyKeyboardMarkup:

    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="👥 Користувачі",
                ),
                KeyboardButton(
                    text="📦 Замовлення",
                ),
            ],
            [
                KeyboardButton(
                    text="📊 Статистика",
                ),
                KeyboardButton(
                    text="👤 Профіль",
                ),
            ],
            *([[KeyboardButton(text=ADMIN_PANEL_BUTTON)]] if settings.WEBAPP_URL else []),
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію...",
    )


def admin_staff_menu() -> ReplyKeyboardMarkup:

    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="➕ Додати працівника магазину",
                ),
                KeyboardButton(
                    text="➕ Додати кур'єра",
                ),
            ],
            [
                KeyboardButton(
                    text="⬅️ Назад",
                ),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію...",
    )


def admin_users_menu() -> ReplyKeyboardMarkup:

    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="➕ Створити працівника магазину",
                ),
                KeyboardButton(
                    text="➕ Створити кур'єра",
                ),
            ],
            [
                KeyboardButton(
                    text="🏪 Працівники магазинів",
                ),
                KeyboardButton(
                    text="🚴 Кур'єри",
                ),
            ],
            [
                KeyboardButton(
                    text="⬅️ Назад",
                ),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію...",
    )


def courier_main_menu(courier=None) -> ReplyKeyboardMarkup:
    from app.models.user import CourierAvailability

    # Determine shift button based on courier availability
    shift_button_text = "🟢 Почати зміну"
    break_button_text = None
    availability = getattr(courier, "availability", None) if courier else None
    if availability in (CourierAvailability.AVAILABLE, CourierAvailability.BUSY):
        shift_button_text = "🔴 Завершити зміну"
        break_button_text = COURIER_BREAK_START
    elif availability == CourierAvailability.ON_BREAK:
        shift_button_text = "🔴 Завершити зміну"
        break_button_text = COURIER_BREAK_END

    shift_row = [KeyboardButton(text=shift_button_text)]
    if break_button_text:
        shift_row.append(KeyboardButton(text=break_button_text))

    return ReplyKeyboardMarkup(
        keyboard=[
            shift_row,
            [
                KeyboardButton(
                    text="📦 Вільні замовлення",
                ),
            ],
            [
                KeyboardButton(
                    text="📋 Мої замовлення",
                ),
            ],
            [
                KeyboardButton(
                    text="👤 Профіль",
                ),
                KeyboardButton(
                    text="📊 Статистика",
                ),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію...",
    )


def manager_main_menu(active_count: int = 0, all_count: int = 0, incoming_count: int = 0) -> ReplyKeyboardMarkup:

    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📦 Створити заявку",
                ),
                KeyboardButton(
                    text="🛒 Замовити товар",
                ),
            ],
            [
                KeyboardButton(
                    text=f"🟡 Активні замовлення ({active_count})",
                ),
            ],
            [
                KeyboardButton(
                    text=f"📋 Всі замовлення ({all_count})",
                ),
            ],
            [
                KeyboardButton(
                    text=f"📥 До нас їдуть ({incoming_count})",
                ),
                KeyboardButton(
                    text="📦 Замовили",
                ),
            ],
            [
                KeyboardButton(
                    text="👥 Кур'єри",
                ),
                KeyboardButton(
                    text="📊 Статистика",
                ),
            ],
            [
                KeyboardButton(
                    text="👤 Профіль",
                ),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію...",
    )