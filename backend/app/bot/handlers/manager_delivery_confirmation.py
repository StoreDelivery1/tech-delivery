"""Delivery confirmation workflow handlers for managers."""

import logging

from aiogram import Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from app.bot.bot import bot
from app.bot.filters.roles import ManagerFilter
from app.database.session import SessionLocal
from app.bot.utils.store_formatter import format_store_name
from app.models.order import Order, OrderStatus
from app.services.activation_service import ActivationService
from app.services.notification_service import NotificationService
from app.services.order_status_service import OrderStatusService

logger = logging.getLogger(__name__)
router = Router()
router.message.filter(ManagerFilter())
router.callback_query.filter(ManagerFilter())


@router.callback_query(lambda callback: callback.data and callback.data.startswith("confirm_delivery:"), ManagerFilter())
async def confirm_delivery_callback(callback: CallbackQuery):
    """Manager confirms that goods were received from courier."""
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        manager = ActivationService.get_manager(
            db,
            callback.from_user.id,
        )

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            await callback.answer("❌ Замовлення не знайдено", show_alert=True)
            return

        # Verify manager is from destination store
        if order.to_store_id != manager.store_id:
            await callback.answer("❌ Ви не маєте доступу до цієї доставки", show_alert=True)
            return

        if order.status != OrderStatus.AWAITING_CONFIRMATION:
            await callback.answer("❌ Доставка не потребує підтвердження", show_alert=True)
            return

        # Confirm delivery
        order = OrderStatusService.confirm_delivery(db, order)

        logger.info(
            "Delivery confirmed | order_id=%s order_number=%s manager_id=%s",
            order.id,
            order.number,
            manager.id,
        )

        # Send notifications
        await NotificationService.notify_delivery_confirmed(bot, order)
        await NotificationService.notify_delivery_confirmed_to_creator(bot, order)

        db.add(order)
        db.commit()

        await callback.message.edit_text(
            f"✅ Доставка підтверджена\n\n📦 {order.number}",
            reply_markup=None
        )
        await callback.answer("✅ Спасибо! Доставка підтверджена.")

    except ValueError as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("report_delivery_problem:"), ManagerFilter())
async def report_delivery_problem_callback(callback: CallbackQuery):
    """Manager reports a problem with the delivery."""
    db = SessionLocal()

    try:
        order_id = int(callback.data.split(":", 1)[1])

        manager = ActivationService.get_manager(
            db,
            callback.from_user.id,
        )

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            await callback.answer("❌ Замовлення не знайдено", show_alert=True)
            return

        # Verify manager is from destination store
        if order.to_store_id != manager.store_id:
            await callback.answer("❌ Ви не маєте доступу до цієї доставки", show_alert=True)
            return

        if order.status != OrderStatus.AWAITING_CONFIRMATION:
            await callback.answer("❌ Доставка не потребує підтвердження", show_alert=True)
            return

        # Report problem
        order = OrderStatusService.report_problem(db, order)

        logger.info(
            "Delivery problem reported | order_id=%s order_number=%s manager_id=%s",
            order.id,
            order.number,
            manager.id,
        )

        # Send notifications
        await NotificationService.notify_delivery_problem_reported(db, bot, order)

        db.add(order)
        db.commit()

        await callback.message.edit_text(
            f"⚠️ Проблема повідомлена адміністратору\n\n📦 {order.number}",
            reply_markup=None
        )
        await callback.answer("✅ Проблема повідомлена. Адміністратор буде в курсі.")

    except ValueError as e:
        await callback.answer(f"❌ {str(e)}", show_alert=True)
    finally:
        db.close()


def _awaiting_from_courier(db, courier_id: int, store_id: int) -> list[Order]:
    return (
        db.query(Order)
        .filter(
            Order.courier_id == courier_id,
            Order.to_store_id == store_id,
            Order.status == OrderStatus.AWAITING_CONFIRMATION,
        )
        .order_by(Order.id)
        .all()
    )


def _parse_batch(data: str) -> tuple[int, int]:
    _, courier_id, store_id = data.split(":", 2)
    return int(courier_id), int(store_id)


@router.callback_query(lambda callback: callback.data and callback.data.startswith("confirm_batch:"), ManagerFilter())
async def confirm_batch_callback(callback: CallbackQuery):
    """Store confirms every order a courier handed over at once."""
    db = SessionLocal()
    try:
        courier_id, store_id = _parse_batch(callback.data)
        manager = ActivationService.get_manager(db, callback.from_user.id)
        if manager is None or manager.store_id != store_id:
            await callback.answer("❌ Ви не маєте доступу до цієї доставки", show_alert=True)
            return

        confirmed = []
        for order in _awaiting_from_courier(db, courier_id, store_id):
            order = OrderStatusService.confirm_delivery(db, order)
            await NotificationService.notify_delivery_confirmed_to_creator(bot, order)
            confirmed.append(order)

        if not confirmed:
            await callback.message.edit_text("✅ Усі ці доставки вже підтверджено.", reply_markup=None)
            await callback.answer()
            return

        courier = confirmed[0].courier
        if courier is not None and courier.telegram_id:
            try:
                await bot.send_message(
                    courier.telegram_id,
                    f"✅ Магазин {format_store_name(confirmed[0].to_store)} підтвердив отримання "
                    f"{len(confirmed)} замовлень.",
                )
            except Exception as exc:
                logger.error("Failed to notify courier about batch confirmation | %s", exc)

        logger.info(
            "Batch delivery confirmed | courier_id=%s store_id=%s count=%s manager_id=%s",
            courier_id, store_id, len(confirmed), manager.id,
        )
        await callback.message.edit_text(
            f"✅ Підтверджено замовлень: {len(confirmed)}\n\n"
            + "\n".join(f"• №{o.number}" for o in confirmed[:40]),
            reply_markup=None,
        )
        await callback.answer("✅ Дякуємо!")
    except ValueError as e:
        await callback.answer(f"❌ {e}", show_alert=True)
    finally:
        db.close()


@router.callback_query(lambda callback: callback.data and callback.data.startswith("confirm_split:"), ManagerFilter())
async def confirm_split_callback(callback: CallbackQuery):
    """Show each order separately so a problem can be reported for one of them."""
    db = SessionLocal()
    try:
        courier_id, store_id = _parse_batch(callback.data)
        manager = ActivationService.get_manager(db, callback.from_user.id)
        if manager is None or manager.store_id != store_id:
            await callback.answer("❌ Ви не маєте доступу до цієї доставки", show_alert=True)
            return
        orders = _awaiting_from_courier(db, courier_id, store_id)
        if not orders:
            await callback.answer("Немає доставок, що чекають підтвердження.", show_alert=True)
            return
        await callback.message.edit_reply_markup(reply_markup=None)
        for order in orders:
            await callback.message.answer(
                f"📦 №{order.number} з {format_store_name(order.from_store)}\n📝 {order.description}",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✅ Підтвердити", callback_data=f"confirm_delivery:{order.id}"),
                    InlineKeyboardButton(text="⚠️ Проблема", callback_data=f"report_delivery_problem:{order.id}"),
                ]]),
            )
        await callback.answer()
    finally:
        db.close()
