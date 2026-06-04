import io
import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatAction
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import MSG_NOTICE_RECEIVED
from secondbrain.bot.notifications import send_confirmation_for_ingestion, send_notice_failed
from secondbrain.bot.queue import enqueue_extraction
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.media_ingestion import MediaIngestionService
from secondbrain.ingestion.classifier import mime_from_filename

router = Router(name="media")
logger = logging.getLogger(__name__)

PDF_MIMES = {"application/pdf"}
IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


async def _ensure_user(message: Message, session: AsyncSession):
    if not message.from_user:
        return None
    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )
    return user


async def _download_bytes(bot: Bot, file_id: str) -> bytes:
    tg_file = await bot.get_file(file_id)
    if not tg_file.file_path:
        raise RuntimeError("Telegram file path missing")
    buffer = io.BytesIO()
    await bot.download_file(tg_file.file_path, destination=buffer)
    return buffer.getvalue()


@router.message(F.photo)
async def handle_photo(message: Message, session: AsyncSession, bot: Bot) -> None:
    user = await _ensure_user(message, session)
    if user is None or not message.photo:
        return

    photo = message.photo[-1]
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    try:
        data = await _download_bytes(bot, photo.file_id)
    except Exception:
        logger.exception("Photo download failed")
        await message.answer("We couldn't download that image. Please send it again.")
        return

    service = MediaIngestionService(session)
    try:
        ingestion = await service.create_from_bytes(
            user=user,
            data=data,
            mime_type="image/jpeg",
            filename="photo.jpg",
            caption=message.caption,
            telegram_message_id=str(message.message_id),
            telegram_chat_id=message.chat.id,
        )
    except Exception:
        logger.exception("Failed to create ingestion")
        await message.answer("We couldn't store that image. Please try again.")
        return

    await _process_ingestion(message, session, ingestion.id, message.chat.id)


@router.message(F.document)
async def handle_document(message: Message, session: AsyncSession, bot: Bot) -> None:
    user = await _ensure_user(message, session)
    if user is None or not message.document:
        return

    doc = message.document
    mime = doc.mime_type or mime_from_filename(doc.file_name or "file.bin")
    if mime not in PDF_MIMES and mime not in IMAGE_MIMES and not mime.startswith("image/"):
        await message.answer("Send a PDF or image (screenshot, poster, notice).")
        return

    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    try:
        data = await _download_bytes(bot, doc.file_id)
    except Exception:
        logger.exception("Document download failed")
        await message.answer("We couldn't download that file. Please send it again.")
        return

    filename = doc.file_name or ("document.pdf" if mime == "application/pdf" else "upload.jpg")
    service = MediaIngestionService(session)
    try:
        ingestion = await service.create_from_bytes(
            user=user,
            data=data,
            mime_type=mime,
            filename=filename,
            caption=message.caption,
            telegram_message_id=str(message.message_id),
            telegram_chat_id=message.chat.id,
        )
    except Exception:
        logger.exception("Failed to create ingestion")
        await message.answer("We couldn't store that file. Please try again.")
        return

    await _process_ingestion(message, session, ingestion.id, message.chat.id)


async def _process_ingestion(
    message: Message,
    session: AsyncSession,
    ingestion_id,
    chat_id: int,
) -> None:
    # Commit before enqueue so worker can see the new ingestion row.
    await session.commit()
    enqueued = await enqueue_extraction(ingestion_id, chat_id)
    if enqueued:
        await message.answer(MSG_NOTICE_RECEIVED)
        return

    # Fallback: no Redis — extract inline
    service = MediaIngestionService(session)
    try:
        await service.run_extraction(ingestion_id)
        await session.commit()
        from secondbrain.bot.personalized import render_confirmation
        from secondbrain.db.repositories.ingestion import IngestionRepository
        from secondbrain.extraction.schemas_v1 import ExtractionResultV1

        repo = IngestionRepository(session)
        ingestion = await repo.get_by_id(ingestion_id)
        extraction = await repo.get_extraction(ingestion_id)
        user = await _ensure_user(message, session)
        if extraction and user:
            result = ExtractionResultV1.model_validate(extraction.structured)
            overall = extraction.overall_confidence or 0.0
            ui = dict(extraction.structured.get("_ui", {}))
            email_subject = None
            if ingestion and ingestion.source_type == "gmail":
                from secondbrain.integrations.gmail import subject_from_ingestion_text

                email_subject = subject_from_ingestion_text(ingestion.raw_text)
            body, keyboard, _, _ui = render_confirmation(
                ingestion_id=ingestion_id,
                user=user,
                result=result,
                overall_confidence=overall,
                ui_state=ui,
                ingestion_channel=ingestion.source_type if ingestion else None,
                email_subject=email_subject,
            )
            await message.answer(body, reply_markup=keyboard)
            return
    except RuntimeError as exc:
        if "PDF" in str(exc):
            await message.answer(str(exc))
            return
        logger.exception("Inline notice processing failed")
        await send_notice_failed(chat_id, exc)
        return
    except Exception as exc:
        logger.exception("Inline extraction failed")
        await send_notice_failed(chat_id, exc)
