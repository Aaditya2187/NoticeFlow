import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.ingestion import Ingestion
from secondbrain.db.models.user import User
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.bot.message_hints import attach_ui_to_payload, initial_ui_state
from secondbrain.domain.user_profile import build_extraction_context, get_tailor
from secondbrain.extraction.pipeline import prompt_version, run_text_extraction
from secondbrain.extraction.schemas_v1 import ExtractionResultV1


class IngestionService:
    def __init__(self, session: AsyncSession) -> None:
        self._ingestions = IngestionRepository(session)

    async def process_text(
        self,
        user: User,
        text: str,
        telegram_message_id: str | None,
        source_type: str = "plain_text",
        *,
        message_hint: str | None = None,
    ) -> tuple[Ingestion, ExtractionResultV1, float]:
        ingestion = await self._ingestions.create_text_ingestion(
            user_id=user.id,
            raw_text=text,
            telegram_message_id=telegram_message_id,
            source_type=source_type,
        )
        try:
            user_context = build_extraction_context(user, message_hint=message_hint)
            result, overall, model_id = await run_text_extraction(
                text,
                received_at=ingestion.received_at,
                user_timezone=user.timezone,
                source_type=source_type,
                user_context=user_context,
            )
            structured = attach_ui_to_payload(
                result.model_dump(mode="json"),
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
            return ingestion, result, overall
        except Exception:
            await self._ingestions.mark_failed(ingestion)
            raise
