"""Gmail → ingestion pipeline."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.notifications import send_confirmation_for_ingestion, send_extraction_failed
from secondbrain.config import get_settings
from secondbrain.db.models.user import User
from secondbrain.domain.ingestion_service import IngestionService
from secondbrain.extraction.gmail_screen import should_ingest_gmail_email
from secondbrain.integrations.gmail import list_unprocessed_messages, mark_processed, message_to_plain_text
from secondbrain.integrations.gmail_status import record_gmail_poll_checked

logger = logging.getLogger(__name__)


async def users_with_gmail_enabled(session: AsyncSession) -> list[User]:
    result = await session.execute(select(User))
    users = list(result.scalars().all())
    enabled: list[User] = []
    for user in users:
        gmail = (user.preferences or {}).get("gmail") or {}
        if gmail.get("enabled") and gmail.get("refresh_token"):
            enabled.append(user)
    return enabled


async def poll_user_gmail(session: AsyncSession, user: User) -> int:
    settings = get_settings()
    if not settings.enable_gmail_sync:
        return 0

    prefs = dict(user.preferences or {})
    gmail_conf = dict(prefs.get("gmail") or {})
    if not gmail_conf.get("enabled"):
        return 0

    processed = 0
    record_gmail_poll_checked(gmail_conf)
    try:
        messages = await list_unprocessed_messages(
            gmail_conf,
            query=settings.gmail_poll_query,
            max_results=5,
            max_age_days=settings.gmail_poll_max_age_days,
        )
    except Exception:
        logger.exception("Gmail list failed for user %s", user.id)
        return 0

    prefs["gmail"] = gmail_conf
    user.preferences = prefs
    await session.flush()

    service = IngestionService(session)
    for message in messages:
        subject, body, msg_id = message_to_plain_text(message)
        if len(body) < 20:
            await mark_processed(gmail_conf, msg_id)
            continue

        should_ingest, screen_reason = await should_ingest_gmail_email(
            subject=subject,
            body=body,
            user=user,
        )
        if not should_ingest:
            await mark_processed(gmail_conf, msg_id)
            logger.info(
                "Gmail skipped %s for user %s (%s): %s",
                msg_id,
                user.id,
                subject,
                screen_reason,
            )
            continue

        dedupe_key = f"email:{msg_id}"
        try:
            ingestion, _, _ = await service.process_text(
                user=user,
                text=body,
                telegram_message_id=dedupe_key,
                source_type="gmail",
            )
            await session.commit()
            if user.telegram_id:
                await send_confirmation_for_ingestion(ingestion.id, user.telegram_id)
            await mark_processed(gmail_conf, msg_id)
            processed += 1
            logger.info("Processed Gmail message %s for user %s: %s", msg_id, user.id, subject)
        except RuntimeError as exc:
            await session.rollback()
            if user.telegram_id:
                await send_extraction_failed(user.telegram_id, exc)
        except Exception:
            logger.exception("Gmail ingest failed for message %s", msg_id)
            await session.rollback()

    prefs = dict(user.preferences or {})
    prefs["gmail"] = gmail_conf
    user.preferences = prefs
    return processed
