"""Background loop that reminds couriers about the end of lunch and ends it after an hour."""

import asyncio
import logging

from aiogram import Bot

from app.database.session import SessionLocal
from app.services.courier_service import CourierService

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = 30


async def process_breaks_once(bot: Bot) -> None:
    from app.bot.keyboards.main_menu import courier_main_menu
    from app.services.distribution_service import DistributionService

    db = SessionLocal()
    try:
        for courier in CourierService.due_break_warnings(db):
            if not courier.telegram_id:
                continue
            try:
                await bot.send_message(
                    courier.telegram_id,
                    "⏰ До кінця обіду залишилось 10 хвилин.",
                )
            except Exception as exc:
                logger.warning("Break reminder failed | courier_id=%s | %s", courier.id, exc)

        for courier in CourierService.expire_breaks(db):
            logger.info("Lunch break ended automatically | courier_id=%s", courier.id)
            if not courier.telegram_id:
                continue
            try:
                await bot.send_message(
                    courier.telegram_id,
                    "✅ Обід завершено — ви знову на зміні. Нові заявки надходитимуть як завжди.",
                    reply_markup=courier_main_menu(courier),
                )
                await DistributionService.distribute_next_waiting_order(bot, db, courier)
            except Exception as exc:
                logger.warning("Break end notice failed | courier_id=%s | %s", courier.id, exc)
    finally:
        db.close()


async def run_break_watcher(bot: Bot) -> None:
    logger.info("Courier break watcher started.")
    while True:
        try:
            await process_breaks_once(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Courier break watcher iteration failed")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)
