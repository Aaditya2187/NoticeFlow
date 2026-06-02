"""Extraction orchestration."""

from datetime import datetime

from secondbrain.extraction.gemini_client import extract_multimodal, extract_text
from secondbrain.extraction.normalize import apply_validation
from secondbrain.extraction.prompts import PROMPT_VERSION
from secondbrain.extraction.schemas_v1 import ExtractionResultV1
from secondbrain.ingestion.preprocess import PreparedMedia


async def run_text_extraction(
    text: str,
    *,
    received_at: datetime,
    user_timezone: str,
    source_type: str = "plain_text",
    user_context: str | None = None,
) -> tuple[ExtractionResultV1, float, str]:
    result, model_id = await extract_text(
        text,
        received_at=received_at,
        user_timezone=user_timezone,
        source_type=source_type,
        user_context=user_context,
    )
    validated, overall = apply_validation(
        result,
        source_text=text,
        received_at=received_at,
        tz_name=user_timezone,
    )
    return validated, overall, model_id


async def run_media_extraction(
    prepared: PreparedMedia,
    *,
    received_at: datetime,
    user_timezone: str,
    source_type: str,
    user_context: str | None = None,
) -> tuple[ExtractionResultV1, float, str]:
    if prepared.image_bytes:
        result, model_id = await extract_multimodal(
            prepared.image_bytes,
            prepared.image_mime,
            source_text=prepared.source_text,
            received_at=received_at,
            user_timezone=user_timezone,
            source_type=source_type,
            user_context=user_context,
        )
    elif prepared.source_text:
        result, model_id = await extract_text(
            prepared.source_text,
            received_at=received_at,
            user_timezone=user_timezone,
            source_type=source_type,
            user_context=user_context,
        )
    else:
        raise RuntimeError(
            "Could not read this PDF. Send a screenshot of the notice instead."
        )
    validated, overall = apply_validation(
        result,
        source_text=prepared.source_text or "",
        received_at=received_at,
        tz_name=user_timezone,
    )
    return validated, overall, model_id


def prompt_version() -> str:
    return PROMPT_VERSION
