"""Media ingestion: store file, run extraction (sync or via worker)."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.user import User
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.db.repositories.media import MediaRepository
from secondbrain.extraction.schemas_v1 import ExtractionResultV1
from secondbrain.bot.message_hints import attach_ui_to_payload, initial_ui_state
from secondbrain.ingestion.message_context import load_message_hint
from secondbrain.domain.user_profile import build_extraction_context, get_tailor
from secondbrain.ingestion.classifier import classify_document, classify_image
from secondbrain.ingestion.preprocess import preprocess_upload
from secondbrain.storage import get_storage

logger = logging.getLogger(__name__)


class MediaIngestionService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._ingestions = IngestionRepository(session)
        self._media = MediaRepository(session)
        self._storage = get_storage()
    async def create_from_bytes(
        self,
        user: User,
        data: bytes,
        mime_type: str,
        filename: str,
        *,
        caption: str | None,
        telegram_message_id: str | None,
        telegram_chat_id: int,
        source_type: str | None = None,
        message_hint: str | None = None,
    ):
        from secondbrain.bot.message_hints import split_caption_and_hint

        caption_for_classify, hint_from_caption = split_caption_and_hint(caption)
        merged_hint = message_hint or hint_from_caption

        if mime_type.startswith("image/"):
            resolved_type = source_type or classify_image(caption_for_classify)
        else:
            resolved_type = source_type or classify_document(
                mime_type, filename, caption_for_classify
            )

        ingestion = await self._ingestions.create_media_ingestion(
            user_id=user.id,
            source_type=resolved_type,
            content_hash=IngestionRepository.hash_bytes(data),
            telegram_message_id=telegram_message_id,
            telegram_chat_id=telegram_chat_id,
            message_hint=merged_hint,
        )

        storage_key = self._storage.build_key(user.id, ingestion.id, filename)
        await self._storage.save(storage_key, data)
        await self._media.create(
            ingestion_id=ingestion.id,
            storage_key=storage_key,
            mime_type=mime_type,
            byte_size=len(data),
        )
        return ingestion

    async def run_extraction(self, ingestion_id: uuid.UUID) -> tuple[ExtractionResultV1, float]:
        from secondbrain.db.models.ingestion import Ingestion
        from secondbrain.db.models.user import User

        result = await self._session.execute(
            select(Ingestion, User)
            .join(User, User.id == Ingestion.user_id)
            .where(Ingestion.id == ingestion_id)
        )
        row = result.one_or_none()
        if row is None:
            raise ValueError("Ingestion not found")

        ingestion, user = row
        await self._ingestions.mark_processing(ingestion)

        media = await self._media.get_primary(ingestion.id)
        if media is None:
            raise ValueError("No media for ingestion")

        raw = await self._storage.load(media.storage_key)
        prepared = preprocess_upload(raw, media.mime_type, media.storage_key.split("/")[-1])

        from secondbrain.extraction.pipeline import prompt_version, run_media_extraction

        message_hint = load_message_hint(ingestion.raw_text)
        user_context = build_extraction_context(user, message_hint=message_hint)
        try:
            extraction, overall, model_id = await run_media_extraction(
                prepared,
                received_at=ingestion.received_at,
                user_timezone=user.timezone,
                source_type=ingestion.source_type,
                user_context=user_context,
            )
            structured = attach_ui_to_payload(
                extraction.model_dump(mode="json"),
                initial_ui_state(
                    message_hint=message_hint,
                    tailor_configured=get_tailor(user).is_configured(),
                ),
            )
            await self._ingestions.save_extraction(
                ingestion,
                structured=structured,
                overall_confidence=overall,
                model_id=model_id,
                prompt_version=prompt_version(),
            )
            return extraction, overall
        except Exception:
            await self._ingestions.mark_failed(ingestion)
            raise
