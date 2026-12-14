from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)


def accept_order_keyboard(
    order_id: int,
) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Прийняти",
                    callback_data=f"accept:{order_id}",
                )
            ]
        ]
    )


def picked_up_keyboard(
    order_id: int,
) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📦 Забрав товар",
                    callback_data=f"pickup:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Відмовитися від замовлення",
                    callback_data=f"decline:{order_id}",
                )
            ],
        ]
    )


def delivering_keyboard(
    order_id: int,
) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚚 В дорозі",
                    callback_data=f"delivering:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏬 Залишити на складі",
                    callback_data=f"leave:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Відмовитися від замовлення",
                    callback_data=f"decline:{order_id}",
                )
            ],
        ]
    )


def delivered_keyboard(
    order_id: int,
) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📍 Передано магазину",
                    callback_data=f"delivered:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏬 Залишити на складі",
                    callback_data=f"leave:{order_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Відмовитися від замовлення",
                    callback_data=f"decline:{order_id}",
                )
            ],
        ]
    )


def batch_pickup_keyboard(store_id: int, count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"📦 Забрав усі ({count})", callback_data=f"pickup_all:{store_id}")
    ]])


def batch_handover_keyboard(store_id: int, count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"📍 Передав усі ({count})", callback_data=f"deliver_all:{store_id}")
    ]])


def confirm_decline_order_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Так, відмовитися",
                    callback_data=f"decline_confirm:{order_id}",
                ),
                InlineKeyboardButton(
                    text="↩️ Ні",
                    callback_data=f"decline_cancel:{order_id}",
                ),
            ]
        ]
    )

def leave_warehouse_keyboard(
    order_id: int,
    warehouses: list[tuple[str, str]],
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"🏬 {label}",
                callback_data=f"leave_wh:{order_id}:{key}",
            )
        ]
        for key, label in warehouses
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text="↩️ Скасувати",
                callback_data=f"leave_cancel:{order_id}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
