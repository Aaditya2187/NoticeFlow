"""Browser extension ingest — same pipeline as Telegram text."""

from __future__ import annotations

import logging

import hashlib

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.api.deps import get_extension_user, get_session
from secondbrain.bot.notifications import send_confirmation_for_ingestion
from secondbrain.db.models.user import User
from secondbrain.domain.ingestion_service import IngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["ingest"])


class ExtensionIngestRequest(BaseModel):
    text: str = Field(min_length=10, max_length=50000)
    url: str | None = Field(default=None, max_length=2048)
    title: str | None = Field(default=None, max_length=512)


class ExtensionIngestResponse(BaseModel):
    ok: bool
    ingestion_id: str
    items_found: int
    telegram_notified: bool


@router.post("/ingest", response_model=ExtensionIngestResponse)
async def ingest_from_extension(
    body: ExtensionIngestRequest,
    user: User = Depends(get_extension_user),
    session: AsyncSession = Depends(get_session),
) -> ExtensionIngestResponse:
    parts: list[str] = []
    if body.url:
        parts.append(f"Source URL: {body.url}")
    if body.title:
        parts.append(f"Page title: {body.title}")
    parts.append(body.text.strip())
    combined = "\n\n".join(parts)

    service = IngestionService(session)
    dedupe = hashlib.sha256(combined.encode("utf-8")).hexdigest()[:16]
    ingestion, result, _overall = await service.process_text(
        user=user,
        text=combined,
        telegram_message_id=f"ext:{dedupe}",
        source_type="web_link",
    )
    await session.commit()

    notified = False
    if user.telegram_id:
        try:
            await send_confirmation_for_ingestion(ingestion.id, user.telegram_id)
            notified = True
        except Exception:
            logger.exception("Failed to notify Telegram for extension ingest %s", ingestion.id)

    return ExtensionIngestResponse(
        ok=True,
        ingestion_id=str(ingestion.id),
        items_found=len(result.items),
        telegram_notified=notified,
    )
