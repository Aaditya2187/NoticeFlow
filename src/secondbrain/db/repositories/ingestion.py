import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from secondbrain.db.models.extraction_result import ExtractionResult
from secondbrain.db.models.ingestion import Ingestion


class IngestionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def hash_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    async def create_media_ingestion(
        self,
        user_id: uuid.UUID,
        source_type: str,
        content_hash: str,
        telegram_message_id: str | None,
        telegram_chat_id: int,
        *,
        message_hint: str | None = None,
    ) -> Ingestion:
        from secondbrain.ingestion.message_context import encode_ingestion_hint

        ingestion = Ingestion(
            user_id=user_id,
            status="queued",
            source_type=source_type,
            telegram_message_id=telegram_message_id,
            telegram_chat_id=telegram_chat_id,
            content_hash=content_hash,
            raw_text=encode_ingestion_hint(message_hint),
            received_at=datetime.now(timezone.utc),
        )
        self._session.add(ingestion)
        await self._session.flush()
        return ingestion

    async def mark_processing(self, ingestion: Ingestion) -> None:
        ingestion.status = "processing"

    async def create_text_ingestion(
        self,
        user_id: uuid.UUID,
        raw_text: str,
        telegram_message_id: str | None,
        source_type: str = "plain_text",
    ) -> Ingestion:
        ingestion = Ingestion(
            user_id=user_id,
            status="processing",
            source_type=source_type,
            raw_text=raw_text,
            telegram_message_id=telegram_message_id,
            content_hash=self.hash_text(raw_text),
            received_at=datetime.now(timezone.utc),
        )
        self._session.add(ingestion)
        await self._session.flush()
        return ingestion

    async def get_by_id(self, ingestion_id: uuid.UUID) -> Ingestion | None:
        result = await self._session.execute(select(Ingestion).where(Ingestion.id == ingestion_id))
        return result.scalar_one_or_none()

    async def get_by_short_id(self, short_id: str, user_id: uuid.UUID) -> Ingestion | None:
        """Resolve first 12 hex chars of ingestion UUID for compact callback_data."""
        if len(short_id) != 12:
            return None
        result = await self._session.execute(
            select(Ingestion).where(
                Ingestion.user_id == user_id,
                Ingestion.status == "awaiting_confirmation",
            )
        )
        for ingestion in result.scalars().all():
            if ingestion.id.hex[:12] == short_id:
                return ingestion
        return None

    async def get_latest_awaiting_confirmation(
        self,
        user_id: uuid.UUID,
        *,
        within_minutes: int = 20,
    ) -> Ingestion | None:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=within_minutes)
        result = await self._session.execute(
            select(Ingestion)
            .where(
                Ingestion.user_id == user_id,
                Ingestion.status == "awaiting_confirmation",
                Ingestion.received_at >= cutoff,
            )
            .order_by(Ingestion.received_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_awaiting_with_pending_date_edit(self, user_id: uuid.UUID) -> Ingestion | None:
        result = await self._session.execute(
            select(Ingestion)
            .where(
                Ingestion.user_id == user_id,
                Ingestion.status == "awaiting_confirmation",
            )
            .order_by(Ingestion.received_at.desc())
        )
        for ingestion in result.scalars().all():
            extraction = await self.get_extraction(ingestion.id)
            if extraction is None:
                continue
            ui = (extraction.structured or {}).get("_ui") or {}
            if ui.get("date_edit_item") is not None:
                return ingestion
        return None

    async def get_extraction(self, ingestion_id: uuid.UUID) -> ExtractionResult | None:
        result = await self._session.execute(
            select(ExtractionResult).where(ExtractionResult.ingestion_id == ingestion_id)
        )
        return result.scalar_one_or_none()

    async def get_with_extraction(self, ingestion_id: uuid.UUID) -> Ingestion | None:
        result = await self._session.execute(
            select(Ingestion)
            .where(Ingestion.id == ingestion_id)
            .options(selectinload(Ingestion.extraction_result))
        )
        return result.scalar_one_or_none()

    async def save_extraction(
        self,
        ingestion: Ingestion,
        structured: dict,
        overall_confidence: float,
        model_id: str,
        prompt_version: str,
        raw_model: dict | None = None,
    ) -> ExtractionResult:
        extraction = ExtractionResult(
            ingestion_id=ingestion.id,
            schema_version="1",
            structured=structured,
            raw_model=raw_model,
            overall_confidence=overall_confidence,
            model_id=model_id,
            prompt_version=prompt_version,
        )
        self._session.add(extraction)
        ingestion.status = "awaiting_confirmation"
        await self._session.flush()
        return extraction

    async def mark_failed(self, ingestion: Ingestion) -> None:
        ingestion.status = "failed"

    async def mark_committed(self, ingestion: Ingestion) -> None:
        ingestion.status = "committed"

    async def mark_discarded(self, ingestion: Ingestion) -> None:
        ingestion.status = "expired"
