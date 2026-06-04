"""Send extraction results and reminders to Telegram."""

import logging
import uuid

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from secondbrain.bot.copy import divider, header, muted, user_facing_error
from secondbrain.bot.keyboards import reminder_action_keyboard
from secondbrain.bot.personalized import render_confirmation
from secondbrain.config import get_settings
from secondbrain.db.models.reminder import Reminder
from secondbrain.db.repositories.user import UserRepository
from secondbrain.db.session import async_session_factory
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.extraction.schemas_v1 import ExtractionResultV1
from secondbrain.integrations.gmail import subject_from_ingestion_text
from secondbrain.reminders.formatters import format_reminder_message

logger = logging.getLogger(__name__)


def _bot() -> Bot:
    settings = get_settings()
    return Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


async def send_confirmation_for_ingestion(ingestion_id: uuid.UUID, chat_id: int) -> None:
    settings = get_settings()
    if not settings.telegram_bot_token:
        logger.error("Cannot notify: TELEGRAM_BOT_TOKEN missing")
        return

    async with async_session_factory() as session:
        repo = IngestionRepository(session)
        ingestion = await repo.get_by_id(ingestion_id)
        extraction = await repo.get_extraction(ingestion_id)
        if ingestion is None or extraction is None:
            logger.warning("Ingestion %s missing for notification", ingestion_id)
            return

        result = ExtractionResultV1.model_validate(extraction.structured)
        overall = extraction.overall_confidence or 0.0
        user = await UserRepository(session).get_by_id(ingestion.user_id)
        if user is None:
            from secondbrain.bot.formatters import format_confirmation_message
            from secondbrain.bot.keyboards import build_confirmation_keyboard

            body = format_confirmation_message(result, overall)
            keyboard = build_confirmation_keyboard(ingestion_id, result)
        else:
            email_subject = None
            if ingestion.source_type == "gmail":
                email_subject = subject_from_ingestion_text(ingestion.raw_text)
            body, keyboard, _, _ = render_confirmation(
                ingestion_id=ingestion_id,
                user=user,
                result=result,
                overall_confidence=overall,
                ui_state=dict(extraction.structured.get("_ui", {})),
                ingestion_channel=ingestion.source_type,
                email_subject=email_subject,
            )

    bot = _bot()
    try:
        await bot.send_message(chat_id, body, reply_markup=keyboard)
    finally:
        await bot.session.close()


async def send_notice_failed(chat_id: int, exc: BaseException | None = None, detail: str = "") -> None:
    settings = get_settings()
    if not settings.telegram_bot_token:
        return
    reason = user_facing_error(exc) if exc else detail
    if not reason:
        reason = detail or "Please try again in a moment."
    body = (
        f"{header('Could not read notice')}\n"
        f"{divider()}\n"
        f"{reason}"
    )
    bot = _bot()
    try:
        await bot.send_message(chat_id, body)
    finally:
        await bot.session.close()


# Backwards compatibility
send_extraction_failed = send_notice_failed


async def send_reminder_notification(reminder: Reminder, chat_id: int, tz_name: str) -> None:
    settings = get_settings()
    if not settings.telegram_bot_token:
        return
    if reminder.task is None:
        logger.warning("Reminder %s has no task loaded", reminder.id)
        return

    body = format_reminder_message(reminder.task, reminder.template, tz_name)
    keyboard = reminder_action_keyboard(reminder.id)

    bot = _bot()
    try:
        await bot.send_message(chat_id, body, reply_markup=keyboard)
    finally:
        await bot.session.close()
