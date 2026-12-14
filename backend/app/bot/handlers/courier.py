import logging
from datetime import datetime, timedelta, date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.bot.bot import bot
from app.bot.filters.roles import CourierFilter
from app.bot.keyboards.main_menu import (
    COURIER_BREAK_END,
    COURIER_BREAK_START,
    courier_main_menu,
)
from app.bot.keyboards.order_inline import (
    accept_order_keyboard,
    confirm_decline_order_keyboard,
    delivered_keyboard,
    delivering_keyboard,
    leave_warehouse_keyboard,
    picked_up_keyboard,
)
from app.bot.utils.order_formatter import format_order
from app.bot.utils.store_formatter import display_store_name, format_store_name
from app.bot.utils.time_format import format_kyiv_time
from app.database.session import SessionLocal
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.services.activation_service import ActivationService
from app.services.courier_service import CourierService
from app.services.distribution_service import DistributionService
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)
router = Router()
router.message.filter(CourierFilter())
router.callback_query.filter(CourierFilter())


def is_free_orders_button(text: str | None) -> bool:
    return text in {"📦 Вільні заявки", "📦 Вільні замовлення"}


@router.message(F.text.in_({"📦 Вільні заявки", "📦 Вільні замовлення"}), CourierFilter())
async def free_orders_handler(message: Message):
    db = SessionLocal()

    try:
        courier = ActivationService.get_courier(
            db,
            message.from_user.id,
        )

        open_orders = CourierService.get_open_orders(db)

        if not open_orders:
            await message.answer("📭 Наразі немає доступних заявок.")
            return

        for order in open_orders:
            await message.answer(
                format_order(order),
                reply_markup=accept_order_keyboard(order.id),
            )

    except ValueError as e:
        await message.answer(f"❌ {str(e)}")
    finally:
        db.close()


@router.message(F.text == "📋 Мої замовлення", CourierFilter())
async def my_orders_handler(message: Message):
    db = SessionLocal()

    try:
        courier = ActivationService.get_courier(
            db,
            message.from_user.id,
        )

        my_orders = CourierService.get_orders(db, courier.id)

        if not my_orders:
            await message.answer("📭 У вас немає активних замовлень.")
            return

        text, markup = _orders_panel(my_orders)
        await message.answer(text, reply_markup=markup)

    except ValueError as e:
        await message.answer(f"❌ {str(e)}")
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("accept:"), CourierFilter())
async def accept_order_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        courier = ActivationService.get_courier(
            db,
            callback.from_user.id,
        )

        order = CourierService.accept_order(
            db=db,
            order_id=order_id,
            courier_id=courier.id,
        )

        logger.info(
            "Order accepted | order_id=%s order_number=%s courier_id=%s order_status=%s order.creator=%s",
            order.id,
            order.number,
            courier.id,
            order.status,
            order.creator,
        )
        await NotificationService.notify_order_accepted(bot, order)
        db.add(order)
        db.commit()

        await callback.message.edit_text(
            f"✅ Замовлення прийнято.\n\n{format_order(order)}",
            reply_markup=picked_up_keyboard(order.id),
        )
        await callback.answer()

    except ValueError as e:
        error_msg = str(e)
        if "cannot be accepted" in error_msg.lower():
            await callback.answer("❌ Цю заявку вже прийняв інший кур'єр.", show_alert=True)
        else:
            await callback.answer(f"❌ {error_msg}", show_alert=True)
    except TypeError as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


# ── Shift Management ────────────────────────────────────────────────────────

@router.message(F.text == "🟢 Почати зміну", CourierFilter())
async def start_shift_handler(message: Message):
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)

        courier = CourierService.start_shift(db, courier.id)
        await message.answer(
            "✅ Ви розпочали зміну.\n\n"
            "Тепер ви будете отримувати нові заявки.",
            reply_markup=courier_main_menu(courier),
        )

        # Try to distribute a waiting order to this newly available courier
        await DistributionService.distribute_next_waiting_order(bot, db, courier)

    except ValueError as e:
        await message.answer(f"❌ {str(e)}")
    finally:
        db.close()


@router.message(F.text == "🔴 Завершити зміну", CourierFilter())
async def end_shift_handler(message: Message):
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)

        courier = CourierService.end_shift(db, courier.id)
        await message.answer(
            "✅ Зміну завершено.",
            reply_markup=courier_main_menu(courier),
        )

    except ValueError as e:
        await message.answer(f"❌ {e}")
    finally:
        db.close()


@router.message(F.text == COURIER_BREAK_START, CourierFilter())
async def start_break_handler(message: Message):
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)
        courier = CourierService.start_break(db, courier.id)
        ends_at = format_kyiv_time(CourierService.break_ends_at(courier))
        await message.answer(
            f"🍽 Смачного! Обід триває 1 годину — до {ends_at}.\n\n"
            "Поки ви на обіді, нові заявки не надходитимуть. "
            "За 10 хвилин до кінця я нагадаю, а о "
            f"{ends_at} автоматично поверну вас на зміну.\n\n"
            "Якщо закінчите раніше — натисніть «✅ Повернутися з обіду».",
            reply_markup=courier_main_menu(courier),
        )
    except ValueError as e:
        await message.answer(f"❌ {e}")
    finally:
        db.close()


@router.message(F.text == COURIER_BREAK_END, CourierFilter())
async def end_break_handler(message: Message):
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)
        courier = CourierService.end_break(db, courier.id)
        await message.answer(
            "✅ Ви знову на зміні. Нові заявки надходитимуть як завжди.",
            reply_markup=courier_main_menu(courier),
        )
        await DistributionService.distribute_next_waiting_order(bot, db, courier)
    except ValueError as e:
        await message.answer(f"❌ {e}")
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("pickup:"), CourierFilter())
async def pickup_order_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        courier = ActivationService.get_courier(
            db,
            callback.from_user.id,
        )

        order = CourierService.pick_up_and_go(db, order_id, courier.id)

        logger.info(
            "Order picked up | order_id=%s order_number=%s courier_id=%s order_status=%s order.creator=%s",
            order.id,
            order.number,
            courier.id,
            order.status,
            order.creator,
        )
        await NotificationService.notify_order_picked_up(bot, order)
        db.add(order)
        db.commit()

        await callback.message.edit_text(
            f"🚚 Товар забрано — в дорозі.\n\n{format_order(order)}",
            reply_markup=delivered_keyboard(order.id),
        )
        await callback.answer()

    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("decline:"),
    CourierFilter(),
)
async def decline_order_prompt_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        CourierService.get_declineable_order(db, order_id, courier.id)
        await callback.message.edit_text(
            "Підтвердіть відмову від замовлення. "
            "Воно повернеться до списку доступних заявок.",
            reply_markup=confirm_decline_order_keyboard(order_id),
        )
        await callback.answer()
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("decline_confirm:"),
    CourierFilter(),
)
async def decline_order_confirm_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        order = CourierService.decline_order(
            db=db,
            order_id=order_id,
            courier_id=courier.id,
        )

        logger.info(
            "Order declined by courier | order_id=%s order_number=%s courier_id=%s",
            order.id,
            order.number,
            courier.id,
        )
        await callback.message.edit_text(
            "✅ Ви відмовилися від замовлення. "
            "Його повернуто до списку доступних заявок.",
            reply_markup=None,
        )
        await callback.answer()

    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("decline_cancel:"),
    CourierFilter(),
)
async def decline_order_cancel_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        order = CourierService.get_declineable_order(db, order_id, courier.id)
        keyboard = _keyboard_for_active_order(order)
        await callback.message.edit_text(
            format_order(order),
            reply_markup=keyboard,
        )
        await callback.answer("Відмову скасовано.")
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("delivering:"), CourierFilter())
async def delivering_order_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        courier = ActivationService.get_courier(
            db,
            callback.from_user.id,
        )

        order = CourierService.change_status(
            db=db,
            order_id=order_id,
            courier_id=courier.id,
            new_status=OrderStatus.DELIVERING,
        )

        logger.info(
            "Order delivering | order_id=%s order_number=%s courier_id=%s order_status=%s order.creator=%s",
            order.id,
            order.number,
            courier.id,
            order.status,
            order.creator,
        )
        await NotificationService.notify_order_delivering(bot, order)
        db.add(order)
        db.commit()

        await callback.message.edit_text(
            f"🚚 В дорозі.\n\n{format_order(order)}",
            reply_markup=delivered_keyboard(order.id),
        )
        await callback.answer()

    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("delivered:"), CourierFilter())
async def delivered_order_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        courier = ActivationService.get_courier(
            db,
            callback.from_user.id,
        )

        order = CourierService.hand_over(db, order_id, courier.id)

        logger.info(
            "Order marked as awaiting confirmation | order_id=%s order_number=%s courier_id=%s order_status=%s",
            order.id,
            order.number,
            courier.id,
            order.status,
        )

        # Notify all destination store managers to confirm delivery
        await NotificationService.notify_delivery_confirmation_request(db, bot, order)

        db.add(order)
        db.commit()

        # After transfer, try to distribute a waiting order if courier is now AVAILABLE
        courier_updated = db.get(User, courier.id)
        if courier_updated:
            await DistributionService.distribute_next_waiting_order(bot, db, courier_updated)

        await callback.message.edit_text(
            f"📍 Передано магазину — чекаємо підтвердження.\n\n№{order.number} → {format_store_name(order.to_store)}",
            reply_markup=None,
        )
        await callback.answer()

    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


def _keyboard_for_active_order(order):
    if order.status == OrderStatus.ACCEPTED:
        return picked_up_keyboard(order.id)
    if order.status in (OrderStatus.PICKED_UP, OrderStatus.DELIVERING):
        return delivered_keyboard(order.id)
    return None


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("leave:"),
    CourierFilter(),
)
async def leave_order_prompt_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        order = CourierService.get_leaveable_order(db, order_id, courier.id)
        warehouses = CourierService.available_warehouses_for(db, order)
        db.rollback()
        if not warehouses:
            await callback.answer("❌ Немає доступних складів для цього замовлення.", show_alert=True)
            return
        await callback.message.edit_text(
            f"{format_order(order)}\n\n🏬 На якому складі залишаєте товар?\n"
            "Замовлення буде завершено, а зі складу створиться нове замовлення "
            "до магазину призначення.",
            reply_markup=leave_warehouse_keyboard(order.id, warehouses),
        )
        await callback.answer()
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("leave_wh:"),
    CourierFilter(),
)
async def leave_order_confirm_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        _, order_id_raw, warehouse_key = callback.data.split(":", 2)
        order_id = int(order_id_raw)
        courier = ActivationService.get_courier(db, callback.from_user.id)
        old_order, new_order = CourierService.leave_at_warehouse(
            db=db,
            order_id=order_id,
            courier_id=courier.id,
            warehouse_key=warehouse_key,
        )

        logger.info(
            "Order left at warehouse | order_id=%s order_number=%s courier_id=%s "
            "warehouse_store_id=%s new_order_id=%s new_order_number=%s",
            old_order.id,
            old_order.number,
            courier.id,
            new_order.from_store_id,
            new_order.id,
            new_order.number,
        )

        warehouse_name = format_store_name(new_order.from_store) if new_order.from_store else "—"
        destination_name = format_store_name(new_order.to_store) if new_order.to_store else "—"
        await callback.message.edit_text(
            f"✅ Товар залишено на складі {warehouse_name}.\n\n"
            f"Замовлення №{old_order.number} завершено.\n"
            f"Створено нове замовлення №{new_order.number}: "
            f"{warehouse_name} → {destination_name}.",
            reply_markup=None,
        )
        await callback.answer()

        creator = old_order.creator
        if creator is not None and creator.telegram_id:
            try:
                await bot.send_message(
                    chat_id=creator.telegram_id,
                    text=(
                        f"🏬 Товар за замовленням №{old_order.number} кур'єр залишив "
                        f"на складі {warehouse_name}.\n\n"
                        f"Створено нове замовлення №{new_order.number}: "
                        f"{warehouse_name} → {destination_name}."
                    ),
                )
            except Exception as exc:
                logger.error(
                    "Failed to notify creator about warehouse drop | order_id=%s | %s",
                    old_order.id,
                    exc,
                )

        await DistributionService.distribute_order(
            bot,
            db,
            new_order,
            creator.telegram_id if creator is not None else 0,
        )

    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(
    lambda callback: callback.data and callback.data.startswith("leave_cancel:"),
    CourierFilter(),
)
async def leave_order_cancel_callback(callback: CallbackQuery):
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        order = CourierService.get_leaveable_order(db, order_id, courier.id)
        keyboard = _keyboard_for_active_order(order)
        db.rollback()
        await callback.message.edit_text(format_order(order), reply_markup=keyboard)
        await callback.answer("Скасовано.")
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("pickup_all:"), CourierFilter())
async def pickup_all_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        store_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        done = []
        for order in CourierService.orders_to_pick_up(db, courier.id, store_id):
            try:
                order = CourierService.pick_up_and_go(db, order.id, courier.id)
            except ValueError as exc:
                logger.warning("Batch pickup skipped | order_id=%s | %s", order.id, exc)
                continue
            await NotificationService.notify_order_picked_up(bot, order)
            done.append(order)
        if not done:
            await callback.answer("Немає замовлень, які треба забрати тут.", show_alert=True)
            return
        lines = "\n".join(f"• №{o.number} → {format_store_name(o.to_store)}" for o in done)
        await callback.message.edit_text(
            f"🚚 Забрано замовлень: {len(done)} — усі в дорозі.\n\n{lines}\n\n"
            "Щоб передати, відкрийте «📋 Мої замовлення».",
            reply_markup=None,
        )
        await callback.answer()
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {e}", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("deliver_all:"), CourierFilter())
async def deliver_all_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        store_id = int(callback.data.split(":", 1)[1])
        courier = ActivationService.get_courier(db, callback.from_user.id)
        done = []
        for order in CourierService.orders_to_hand_over(db, courier.id, store_id):
            try:
                order = CourierService.hand_over(db, order.id, courier.id)
            except ValueError as exc:
                logger.warning("Batch hand-over skipped | order_id=%s | %s", order.id, exc)
                continue
            done.append(order)
        if not done:
            await callback.answer("Немає замовлень для цього магазину.", show_alert=True)
            return
        await NotificationService.notify_batch_confirmation_request(db, bot, done, courier)
        await callback.message.edit_text(
            f"📍 Передано в {format_store_name(done[0].to_store)} замовлень: {len(done)}.\n"
            "Чекаємо підтвердження від магазину.",
            reply_markup=None,
        )
        await callback.answer()
        courier_updated = db.get(User, courier.id)
        if courier_updated:
            await DistributionService.distribute_next_waiting_order(bot, db, courier_updated)
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {e}", show_alert=True)
    finally:
        db.close()


# ── One panel for all active orders ───────────────────────────────────────

PANEL_MAX_ORDERS = 40


def _short_store(store) -> str:
    return display_store_name(store) if store is not None else "—"


def _orders_panel(orders: list) -> tuple[str, InlineKeyboardMarkup | None]:
    if not orders:
        return "📭 У вас немає активних замовлень.", None

    to_pick = sorted(
        (o for o in orders if o.status == OrderStatus.ACCEPTED),
        key=lambda o: (_short_store(o.from_store).casefold(), o.id),
    )
    to_hand = sorted(
        (o for o in orders if o.status in (OrderStatus.PICKED_UP, OrderStatus.DELIVERING)),
        key=lambda o: (_short_store(o.to_store).casefold(), o.id),
    )
    rows = []
    for order in to_pick[:PANEL_MAX_ORDERS]:
        rows.append([InlineKeyboardButton(
            text=f"📦 Забрав · №{_short_number(order)} {_short_store(order.from_store)} → {_short_store(order.to_store)}",
            callback_data=f"pn:pick:{order.id}",
        )])
    for order in to_hand[: max(0, PANEL_MAX_ORDERS - len(rows))]:
        rows.append([InlineKeyboardButton(
            text=f"📍 Передав · №{_short_number(order)} → {_short_store(order.to_store)}",
            callback_data=f"pn:hand:{order.id}",
        )])

    bulk = []
    if len(to_pick) >= 2:
        bulk.append(InlineKeyboardButton(text="☑ Забрати кілька…", callback_data="cl:p:open"))
    if len(to_hand) >= 2:
        bulk.append(InlineKeyboardButton(text="☑ Передати кілька…", callback_data="cl:h:open"))
    if bulk:
        rows.append(bulk)
    rows.append([
        InlineKeyboardButton(text="📄 Картки: відмова, склад", callback_data="cl:cards"),
        InlineKeyboardButton(text="🔄 Оновити", callback_data="pn:refresh"),
    ])

    text = (
        f"📋 Мої замовлення ({len(orders)})\n"
        f"• забрати: {len(to_pick)}\n"
        f"• в дорозі: {len(to_hand)}\n\n"
        "Натисніть дію біля замовлення — панель оновиться сама."
    )
    hidden = len(to_pick) + len(to_hand) - min(len(to_pick) + len(to_hand), PANEL_MAX_ORDERS)
    if hidden > 0:
        text += f"\n(Ще {hidden} замовлень — скористайтеся «☑ … кілька».)"
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data.startswith("pn:"), CourierFilter())
async def orders_panel_callback(callback: CallbackQuery):
    parts = callback.data.split(":")
    action = parts[1]
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        note = None
        try:
            if action == "pick":
                order = CourierService.pick_up_and_go(db, int(parts[2]), courier.id)
                await NotificationService.notify_order_picked_up(bot, order)
                note = f"🚚 №{_short_number(order)} забрано — в дорозі"
            elif action == "hand":
                order = CourierService.hand_over(db, int(parts[2]), courier.id)
                await NotificationService.notify_delivery_confirmation_request(db, bot, order)
                note = f"📍 №{_short_number(order)} передано — чекаємо підтвердження"
        except ValueError as exc:
            note = f"❌ {exc}"

        text, markup = _orders_panel(CourierService.get_orders(db, courier.id))
        try:
            await callback.message.edit_text(text, reply_markup=markup)
        except Exception as exc:
            if "message is not modified" not in str(exc):
                raise
        await callback.answer(note or "Оновлено")

        if action == "hand":
            courier_updated = db.get(User, courier.id)
            if courier_updated:
                await DistributionService.distribute_next_waiting_order(bot, db, courier_updated)
    finally:
        db.close()


# ── Checklist: pick up / hand over several orders at once ─────────────────

SHOW_CARDS_LIMIT = 5
_CHECKLIST = {
    "p": {
        "statuses": (OrderStatus.ACCEPTED,),
        "title": "📦 Що ви забрали? Відмітьте замовлення:",
        "go": "✅ Забрав відмічені",
        "store_attr": "from_store",
        "other_attr": "to_store",
        "arrow": "→",
    },
    "h": {
        "statuses": (OrderStatus.PICKED_UP, OrderStatus.DELIVERING),
        "title": "📍 Що ви передали? Відмітьте замовлення:",
        "go": "✅ Передав відмічені",
        "store_attr": "to_store",
        "other_attr": "from_store",
        "arrow": "з",
    },
}


def _short_number(order) -> str:
    return order.number.split("-")[-1].lstrip("0") or order.number


def _checklist_orders(db, courier_id: int, mode: str) -> list:
    orders = [o for o in CourierService.get_orders(db, courier_id) if o.status in _CHECKLIST[mode]["statuses"]]
    attr = _CHECKLIST[mode]["store_attr"]
    return sorted(orders, key=lambda o: (format_store_name(getattr(o, attr)).casefold(), o.id))


def _checklist_markup(orders: list, selected: set[int], mode: str) -> InlineKeyboardMarkup:
    cfg = _CHECKLIST[mode]
    rows = []
    current_store = None
    for order in orders:
        store = getattr(order, cfg["store_attr"])
        if store is not None and store.id != current_store:
            current_store = store.id
            group = [o for o in orders if getattr(o, cfg["store_attr"]) is not None and getattr(o, cfg["store_attr"]).id == store.id]
            all_on = all(o.id in selected for o in group)
            rows.append([InlineKeyboardButton(
                text=f"{'☑' if all_on else '🏪'} {format_store_name(store)} — {'зняти' if all_on else 'усі'} ({len(group)})",
                callback_data=f"cl:{mode}:s:{store.id}",
            )])
        other = getattr(order, cfg["other_attr"])
        mark = "☑" if order.id in selected else "☐"
        rows.append([InlineKeyboardButton(
            text=f"{mark} №{_short_number(order)} {cfg['arrow']} {format_store_name(other)}",
            callback_data=f"cl:{mode}:o:{order.id}",
        )])
    rows.append([
        InlineKeyboardButton(text=f"{cfg['go']} ({len(selected)})", callback_data=f"cl:{mode}:go"),
    ])
    rows.append([InlineKeyboardButton(text="↩️ Закрити", callback_data=f"cl:{mode}:x")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _show_checklist(callback: CallbackQuery, state: FSMContext, db, courier, mode: str, selected: set[int], edit: bool):
    orders = _checklist_orders(db, courier.id, mode)
    if not orders:
        await state.update_data(**{f"cl_{mode}": []})
        await callback.message.edit_text("📭 Таких замовлень зараз немає.", reply_markup=None)
        return
    valid = {o.id for o in orders}
    selected = selected & valid
    await state.update_data(**{f"cl_{mode}": sorted(selected)})
    text = f"{_CHECKLIST[mode]['title']}\nВідмічено: {len(selected)} з {len(orders)}"
    markup = _checklist_markup(orders, selected, mode)
    if edit:
        await callback.message.edit_text(text, reply_markup=markup)
    else:
        await callback.message.answer(text, reply_markup=markup)


@router.callback_query(F.data == "cl:cards", CourierFilter())
async def checklist_show_cards(callback: CallbackQuery):
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        for order in CourierService.get_orders(db, courier.id):
            await callback.message.answer(format_order(order), reply_markup=_keyboard_for_active_order(order))
        await callback.answer()
    finally:
        db.close()


@router.callback_query(F.data.regexp(r"^cl:[ph]:"), CourierFilter())
async def checklist_callback(callback: CallbackQuery, state: FSMContext):
    _, mode, action, *rest = callback.data.split(":")
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        data = await state.get_data()
        selected = set(data.get(f"cl_{mode}") or [])

        if action == "open":
            await _show_checklist(callback, state, db, courier, mode, set(), edit=False)
            await callback.answer()
            return
        if action == "x":
            await state.update_data(**{f"cl_{mode}": []})
            await callback.message.edit_text("Список закрито.", reply_markup=None)
            await callback.answer()
            return
        if action == "o":
            order_id = int(rest[0])
            selected ^= {order_id}
            await _show_checklist(callback, state, db, courier, mode, selected, edit=True)
            await callback.answer()
            return
        if action == "s":
            store_id = int(rest[0])
            attr = _CHECKLIST[mode]["store_attr"]
            group = {
                o.id for o in _checklist_orders(db, courier.id, mode)
                if getattr(o, attr) is not None and getattr(o, attr).id == store_id
            }
            selected = selected - group if group <= selected else selected | group
            await _show_checklist(callback, state, db, courier, mode, selected, edit=True)
            await callback.answer()
            return
        if action != "go":
            await callback.answer()
            return

        if not selected:
            await callback.answer("Спершу відмітьте хоча б одне замовлення.", show_alert=True)
            return

        done = []
        for order_id in sorted(selected):
            try:
                if mode == "p":
                    order = CourierService.pick_up_and_go(db, order_id, courier.id)
                    await NotificationService.notify_order_picked_up(bot, order)
                else:
                    order = CourierService.hand_over(db, order_id, courier.id)
                done.append(order)
            except ValueError as exc:
                logger.warning("Checklist action skipped | mode=%s order_id=%s | %s", mode, order_id, exc)
        await state.update_data(**{f"cl_{mode}": []})

        if not done:
            await callback.message.edit_text("Ці замовлення вже оновлено раніше.", reply_markup=None)
            await callback.answer()
            return

        if mode == "h":
            by_store: dict[int, list] = {}
            for order in done:
                by_store.setdefault(order.to_store_id, []).append(order)
            for orders in by_store.values():
                await NotificationService.notify_batch_confirmation_request(db, bot, orders, courier)
            lines = "\n".join(
                f"• {format_store_name(orders[0].to_store)}: {len(orders)}" for orders in by_store.values()
            )
            text = f"📍 Передано замовлень: {len(done)} — чекаємо підтвердження магазинів.\n\n{lines}"
        else:
            text = f"🚚 Забрано замовлень: {len(done)} — усі в дорозі."

        remaining = _checklist_orders(db, courier.id, mode)
        if remaining:
            text += f"\n\nЩе не {'забрано' if mode == 'p' else 'передано'}: {len(remaining)}."
        next_rows = []
        if mode == "p":
            next_rows.append([InlineKeyboardButton(text="📍 Передати…", callback_data="cl:h:open")])
        if remaining:
            next_rows.append([InlineKeyboardButton(
                text=f"{'📦 Забрати' if mode == 'p' else '📍 Передати'} решту… ({len(remaining)})",
                callback_data=f"cl:{mode}:open",
            )])
        await callback.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=next_rows) if next_rows else None,
        )
        await callback.answer()

        if mode == "h":
            courier_updated = db.get(User, courier.id)
            if courier_updated:
                await DistributionService.distribute_next_waiting_order(bot, db, courier_updated)
    except (ValueError, TypeError) as e:
        await callback.answer(f"❌ {e}", show_alert=True)
    finally:
        db.close()


# ── Courier Statistics ────────────────────────────────────────────────────────

_COURIER_ACTIVE_STATUSES = [
    OrderStatus.ACCEPTED,
    OrderStatus.PICKED_UP,
    OrderStatus.DELIVERING,
]


def _get_courier_orders_for_date_range(db, courier_id: int, date_range: str) -> list:
    """Get all orders assigned to this courier, filtered by date range.
    
    Only returns orders where Order.courier_id == courier_id.
    Never includes other couriers' statistics.
    """
    today = date.today()
    
    # Base query: only orders assigned to this courier
    query = db.query(Order).filter(Order.courier_id == courier_id)
    
    if date_range == "today":
        # Only orders accepted/started today
        query = query.filter(
            Order.created_at.isnot(None),
            Order.created_at >= datetime.combine(today, datetime.min.time()),
            Order.created_at < datetime.combine(today + timedelta(days=1), datetime.min.time()),
        )
    elif date_range == "month":
        # Only orders accepted/started this month
        month_start = today.replace(day=1)
        query = query.filter(
            Order.created_at.isnot(None),
            Order.created_at >= datetime.combine(month_start, datetime.min.time()),
        )
    # else: date_range == "all" - return all orders for this courier
    
    return query.order_by(Order.created_at.desc()).all()


def _calculate_courier_statistics(orders: list) -> dict:
    """Calculate delivery statistics for this courier only.
    
    Statistics include:
    - completed: orders successfully delivered (COMPLETED or DELIVERED for backward compatibility)
    - active: orders in active states (accepted, picked up, delivering)
    """
    completed = sum(1 for o in orders if o.status in (OrderStatus.COMPLETED, OrderStatus.DELIVERED))
    active = sum(1 for o in orders if o.status in _COURIER_ACTIVE_STATUSES)
    
    return {
        "completed": completed,
        "active": active,
    }


def _build_courier_statistics_message(stats: dict, date_range: str) -> str:
    """Build formatted courier statistics message.
    
    Shows only this courier's statistics, never other couriers or system stats.
    """
    range_label = {
        "today": "📅 Сьогодні",
        "month": "📆 Цього місяця",
        "all": "🏆 За весь час",
    }.get(date_range, "🏆 За весь час")
    
    return (
        f"📊 <b>Моя статистика</b>\n\n"
        f"{range_label}\n\n"
        f"📦 <b>Виконано доставок:</b> {stats['completed']}\n"
        f"� <b>Активних доставок:</b> {stats['active']}"
    )


def _build_courier_statistics_keyboard() -> InlineKeyboardMarkup:
    """Build keyboard for courier statistics date range selection.
    
    Uses dedicated courier_stats callbacks to ensure complete isolation.
    """
    buttons = [
        [
            InlineKeyboardButton(
                text="📅 Сьогодні",
                callback_data="courier_stats:today",
            )
        ],
        [
            InlineKeyboardButton(
                text="📆 Цей місяць",
                callback_data="courier_stats:month",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏆 За весь час",
                callback_data="courier_stats:all",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="courier_stats_back",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(F.text == "📊 Статистика", CourierFilter())
async def courier_statistics_handler(message: Message):
    """Display courier's delivery statistics for all time by default."""
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)

        # Get all orders assigned to this courier for all time
        courier_orders = _get_courier_orders_for_date_range(db, courier.id, "all")
        
        # Calculate statistics for this courier only
        stats = _calculate_courier_statistics(courier_orders)
        
        text = _build_courier_statistics_message(stats, "all")
        keyboard = _build_courier_statistics_keyboard()
        
        logger.info(f"[TRACE] Sending message: Statistics report with {len(courier_orders)} orders")
        await message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    finally:
        db.close()


@router.callback_query(F.data.startswith("courier_stats:"), CourierFilter())
async def courier_statistics_callback(callback: CallbackQuery):
    """Handle courier statistics date range selection."""
    db = SessionLocal()
    try:
        date_range = callback.data.split(":", 1)[1]
        
        courier = ActivationService.get_courier(db, callback.from_user.id)

        # Get orders for selected date range
        courier_orders = _get_courier_orders_for_date_range(db, courier.id, date_range)
        
        # Calculate statistics for this courier only
        stats = _calculate_courier_statistics(courier_orders)
        
        text = _build_courier_statistics_message(stats, date_range)
        keyboard = _build_courier_statistics_keyboard()
        
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
        await callback.answer()

    finally:
        db.close()


@router.callback_query(F.data == "courier_stats_back", CourierFilter())
async def courier_stats_back(callback: CallbackQuery):
    """Return to courier main menu from statistics."""
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        
        await callback.message.answer(
            "📋 Головне меню",
            reply_markup=courier_main_menu(courier),
        )
        await callback.answer()

    finally:
        db.close()


# ── Courier Profile ───────────────────────────────────────────────────────────


def _fmt_availability(availability) -> str:
    """Format courier availability status."""
    status_map = {
        "AVAILABLE": "🟢 На зміні",
        "BUSY": "🟡 Виконує доставку",
        "OFFLINE": "⚫ Поза зміною",
    }
    return status_map.get(availability, "—")


def _fmt_last_login(last_login_at) -> str:
    """Format last login timestamp."""
    if not last_login_at:
        return "Ніколи"
    return last_login_at.strftime("%d.%m.%Y %H:%M")


def _build_courier_profile_message(courier) -> str:
    """Build courier profile message (simplified, no store information)."""
    telegram_username = f"@{courier.username}" if courier.username else "Не вказано"
    availability = _fmt_availability(courier.availability.value if courier.availability else None)
    last_login = _fmt_last_login(courier.last_login_at)
    
    return (
        f"👤 <b>Профіль</b>\n\n"
        f"👤 ПІБ: {courier.full_name}\n\n"
        f"🆔 ID: {courier.id}\n\n"
        f"📱 Telegram: {telegram_username}\n\n"
        f"{availability}\n\n"
        f"🕒 Останній вхід: {last_login}\n\n"
        f"────────────────\n\n"
        f"🔒 Персональні дані змінюються адміністратором."
    )


def _build_courier_profile_keyboard() -> InlineKeyboardMarkup:
    """Build courier profile keyboard."""
    buttons = [
        [
            InlineKeyboardButton(
                text="ℹ️ Про акаунт",
                callback_data="courier_profile:account",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="courier_back_to_menu",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(F.text == "👤 Профіль", CourierFilter())
async def courier_profile_handler(message: Message):
    """Display courier profile (simplified, without store information)."""
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, message.from_user.id)
        
        text = _build_courier_profile_message(courier)
        keyboard = _build_courier_profile_keyboard()
        
        await message.answer(text, parse_mode="HTML", reply_markup=keyboard)

    finally:
        db.close()


@router.callback_query(F.data.startswith("courier_profile:"), CourierFilter())
async def courier_profile_callback(callback: CallbackQuery):
    """Handle courier profile sub-pages."""
    db = SessionLocal()
    try:
        category = callback.data.split(":", 1)[1]
        
        courier = ActivationService.get_courier(db, callback.from_user.id)
        
        if category == "account":
            text = (
                "ℹ️ <b>Про акаунт</b>\n\n"
                "Ваш акаунт керується адміністратором.\n\n"
                "<b>Для:</b>\n\n"
                "• переприв'язки Telegram;\n"
                "• відновлення доступу;\n"
                "• зміни персональних даних;\n\n"
                "зверніться до адміністратора."
            )
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(
                    text="⬅️ Назад",
                    callback_data="courier_profile_back",
                )
            ]])
            
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
            await callback.answer()
        else:
            await callback.answer("❌ Невідома категорія", show_alert=True)

    finally:
        db.close()


@router.callback_query(F.data == "courier_profile_back", CourierFilter())
async def courier_profile_back(callback: CallbackQuery):
    """Return to courier profile main page."""
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        
        text = _build_courier_profile_message(courier)
        keyboard = _build_courier_profile_keyboard()
        
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
        await callback.answer()

    finally:
        db.close()


@router.callback_query(F.data == "courier_back_to_menu", CourierFilter())
async def courier_back_to_menu(callback: CallbackQuery):
    """Return to courier main menu."""
    db = SessionLocal()
    try:
        courier = ActivationService.get_courier(db, callback.from_user.id)
        
        await callback.message.answer(
            "📋 Головне меню",
            reply_markup=courier_main_menu(courier),
        )
        await callback.answer()

    finally:
        db.close()
