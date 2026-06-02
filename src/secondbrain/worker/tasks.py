"""Background jobs for extraction and reminders."""

import logging
import uuid

from secondbrain.bot.notifications import send_confirmation_for_ingestion, send_extraction_failed
from secondbrain.config import get_settings
from secondbrain.db.models.task import Task
from secondbrain.db.models.user import User
from secondbrain.db.session import async_session_factory
from secondbrain.domain.gmail_ingestion import poll_user_gmail, users_with_gmail_enabled
from secondbrain.domain.media_ingestion import MediaIngestionService
from secondbrain.extraction.gemini_client import is_retryable_gemini_error
from secondbrain.integrations.google_calendar import GoogleCalendarSync

logger = logging.getLogger(__name__)

EXTRACTION_MAX_TRIES = 3


async def healthcheck_task(ctx: dict) -> str:
    logger.debug("Worker healthcheck OK")
    return "ok"


async def extract_ingestion_job(ctx: dict, ingestion_id: str, chat_id: int) -> str:
    job_try = int(ctx.get("job_try", 1))
    max_tries = int(ctx.get("max_tries", EXTRACTION_MAX_TRIES))
    logger.info(
        "Extracting ingestion %s for chat %s (try %s/%s)",
        ingestion_id,
        chat_id,
        job_try,
        max_tries,
    )
    iid = uuid.UUID(ingestion_id)

    async with async_session_factory() as session:
        service = MediaIngestionService(session)
        try:
            await service.run_extraction(iid)
            await session.commit()
        except RuntimeError as exc:
            await session.commit()
            if is_retryable_gemini_error(exc) and job_try < max_tries:
                logger.warning("Retryable extraction error, ARQ will retry: %s", exc)
                raise
            await send_extraction_failed(chat_id, exc)
            return "failed"
        except Exception as exc:
            logger.exception("Extraction job failed for %s", ingestion_id)
            await session.rollback()
            if is_retryable_gemini_error(exc) and job_try < max_tries:
                raise
            await send_extraction_failed(chat_id, exc)
            return "failed"

    await send_confirmation_for_ingestion(iid, chat_id)
    return "ok"


async def sync_task_to_calendar_job(ctx: dict, task_id: str, action: str = "upsert") -> str:
    tid = uuid.UUID(task_id)
    async with async_session_factory() as session:
        task = await session.get(Task, tid)
        if task is None:
            return "skipped:task_missing"
        user = await session.get(User, task.user_id)
        if user is None:
            return "skipped:user_missing"
        sync = GoogleCalendarSync(session)
        try:
            if action == "delete":
                result = await sync.delete_task_event(user, task)
            else:
                result = await sync.sync_task(user, task)
        except Exception:
            logger.exception("Calendar sync failed for task %s (action=%s)", task_id, action)
            raise
        await session.commit()
        logger.info("Calendar sync task %s: %s", task_id, result)
        return result


async def dispatch_due_reminders(ctx: dict) -> str:
    from secondbrain.bot.notifications import send_reminder_notification
    from secondbrain.db.repositories.reminder import ReminderRepository

    sent_count = 0
    async with async_session_factory() as session:
        repo = ReminderRepository(session)
        due = await repo.claim_due(limit=50)
        for reminder in due:
            user = reminder.user
            if user is None or user.telegram_id is None:
                await repo.mark_failed(reminder)
                continue
            try:
                await send_reminder_notification(
                    reminder, user.telegram_id, user.timezone
                )
                await repo.mark_sent(reminder)
                sent_count += 1
            except Exception:
                logger.exception("Failed to send reminder %s", reminder.id)
                await repo.mark_failed(reminder)
        await session.commit()
    return f"sent:{sent_count}"


async def send_weekly_digest(ctx: dict) -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from secondbrain.bot.notifications import _bot
    from secondbrain.db.repositories.reminder import ReminderRepository
    from secondbrain.domain.reminder_service import ReminderService

    ist = ZoneInfo("Asia/Kolkata")
    now_ist = datetime.now(ist)
    if now_ist.weekday() != 6:
        return "skipped:not_sunday"

    week_start = now_ist.date()
    sent_count = 0

    async with async_session_factory() as session:
        reminder_repo = ReminderRepository(session)
        service = ReminderService(session)
        users = await reminder_repo.users_for_digest()

        bot = _bot()
        try:
            for user in users:
                if await reminder_repo.digest_already_sent(user.id, week_start):
                    continue
                message = await service.build_digest_message(user)
                await bot.send_message(user.telegram_id, message)
                await reminder_repo.record_digest_send(user.id, week_start)
                sent_count += 1
        finally:
            await bot.session.close()
        await session.commit()

    return f"digest:{sent_count}"


async def poll_gmail_job(ctx: dict) -> str:
    settings = get_settings()
    if not settings.enable_gmail_sync:
        return "skipped:gmail_disabled"

    total = 0
    async with async_session_factory() as session:
        users = await users_with_gmail_enabled(session)
        for user in users:
            total += await poll_user_gmail(session, user)
        await session.commit()
    return f"gmail:{total}"
