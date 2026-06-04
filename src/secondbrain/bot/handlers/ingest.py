import logging

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import divider, header, user_facing_error
from secondbrain.branding import APP_NAME
from secondbrain.bot.date_edit import ui_set_confirmation_message_id
from secondbrain.bot.message_hints import split_text_and_hint
from secondbrain.bot.personalized import render_confirmation
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.ingestion_service import IngestionService
from secondbrain.ingestion.url_text import (
    InstagramLinkError,
    fetch_notice_text,
    first_url,
    source_type_for_url,
)

router = Router(name="ingest")
logger = logging.getLogger(__name__)

MIN_TEXT_LENGTH = 5


@router.message(F.text & ~F.text.startswith("/"))
async def handle_text_notice(message: Message, session: AsyncSession) -> None:
    if not message.from_user or not message.text:
        return

    text = message.text.strip()
    body_text, message_hint = split_text_and_hint(text)
    if len(body_text) < MIN_TEXT_LENGTH and not message_hint:
        await message.answer(
            f"{header(APP_NAME)}\n"
            f"{divider()}\n"
            "Please send a longer notice, or <code>/help</code> for guidance."
        )
        return
    if len(body_text) < MIN_TEXT_LENGTH:
        body_text = text

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await user_repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )

    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    service = IngestionService(session)
    try:
        source_type = "plain_text"
        extracted_text = body_text
        url = first_url(body_text)
        if url:
            try:
                fetched = await fetch_notice_text(url)
                if fetched:
                    extracted_text = fetched
                    source_type = source_type_for_url(url)
            except InstagramLinkError as exc:
                await message.answer(exc.user_message)
                return
            except Exception:
                logger.warning("URL fetch failed for %s; falling back to raw text", url)
        ingestion, result, overall = await service.process_text(
            user=user,
            text=extracted_text,
            telegram_message_id=str(message.message_id),
            source_type=source_type,
            message_hint=message_hint,
        )
    except RuntimeError as exc:
        await message.answer(
            f"{header('Service unavailable')}\n{divider()}\n{user_facing_error(exc)}"
        )
        return
    except Exception as exc:
        logger.exception("Notice processing failed")
        await message.answer(
            f"{header('Could not read notice')}\n{divider()}\n{user_facing_error(exc)}"
        )
        return

    extraction = await IngestionRepository(session).get_extraction(ingestion.id)
    ui = {}
    if extraction and extraction.structured:
        ui = dict(extraction.structured.get("_ui", {}))
    body, keyboard, _, ui = render_confirmation(
        ingestion_id=ingestion.id,
        user=user,
        result=result,
        overall_confidence=overall,
        ui_state=ui,
    )
    extraction_row = await IngestionRepository(session).get_extraction(ingestion.id)
    sent = await message.answer(body, reply_markup=keyboard)
    if extraction_row and sent:
        payload = dict(extraction_row.structured or {})
        ui = dict(payload.get("_ui") or {})
        ui = ui_set_confirmation_message_id(ui, sent.message_id)
        if source_type == "plain_text":
            ui["casual_source_text"] = body_text[:500]
        payload["_ui"] = ui
        extraction_row.structured = payload
