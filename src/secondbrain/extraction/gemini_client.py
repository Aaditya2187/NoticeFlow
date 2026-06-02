"""Gemini API client with retries and model fallback chain."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from secondbrain.config import get_settings
from secondbrain.extraction.prompts import build_user_prompt, load_system_prompt
from secondbrain.extraction.schemas_v1 import ExtractionResultV1

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-2.5-flash"
RETRY_DELAYS_SEC = (2, 5, 10)


def get_gemini_client() -> genai.Client | None:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    return genai.Client(api_key=settings.gemini_api_key)


def model_chain(explicit: str | None = None) -> list[str]:
    settings = get_settings()
    if explicit:
        primary = explicit
        rest = settings.gemini_models
        return [primary] + [m for m in rest if m != primary]
    return settings.gemini_models


def is_retryable_gemini_error(exc: BaseException) -> bool:
    if isinstance(exc, genai_errors.ServerError):
        return True
    if isinstance(exc, genai_errors.ClientError):
        code = getattr(exc, "status_code", None)
        if code in (429, 503):
            return True
    text = str(exc).upper()
    return any(
        token in text
        for token in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "HIGH DEMAND")
    )


async def extract_text(
    source_text: str,
    *,
    received_at: datetime,
    user_timezone: str,
    source_type: str = "plain_text",
    user_context: str | None = None,
    model: str | None = None,
) -> tuple[ExtractionResultV1, str]:
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    system_prompt = load_system_prompt()
    user_prompt = build_user_prompt(
        source_text=source_text[:12000],
        received_at_iso=received_at.isoformat(),
        user_timezone=user_timezone,
        source_type=source_type,
        user_context=user_context,
    )
    return await _generate_json(client, model_chain(model), system_prompt, user_prompt, source_type)


async def extract_multimodal(
    image_bytes: bytes,
    mime_type: str,
    *,
    source_text: str | None,
    received_at: datetime,
    user_timezone: str,
    source_type: str,
    user_context: str | None = None,
    model: str | None = None,
) -> tuple[ExtractionResultV1, str]:
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    system_prompt = load_system_prompt()
    user_prompt = build_user_prompt(
        source_text=source_text or "(no OCR text — read the image)",
        received_at_iso=received_at.isoformat(),
        user_timezone=user_timezone,
        source_type=source_type,
        user_context=user_context,
    )
    contents: list = [
        types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
        types.Part.from_text(text=user_prompt),
    ]
    return await _generate_json(
        client, model_chain(model), system_prompt, contents, source_type
    )


async def _generate_json(
    client: genai.Client,
    models: list[str],
    system_prompt: str,
    contents,
    source_type: str,
) -> tuple[ExtractionResultV1, str]:
    schema = ExtractionResultV1.model_json_schema()
    config = types.GenerateContentConfig(
        temperature=0.1,
        response_mime_type="application/json",
        response_schema=schema,
        system_instruction=system_prompt,
    )

    last_error: BaseException | None = None
    for model in models:
        for attempt, delay in enumerate(RETRY_DELAYS_SEC, start=1):
            try:
                response = await client.aio.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                )
                text = response.text
                if not text:
                    raise RuntimeError("Empty response from Gemini")
                try:
                    result = ExtractionResultV1.model_validate_json(text)
                except ValidationError as exc:
                    logger.warning(
                        "Gemini JSON validation failed on %s, repair: %s", model, exc
                    )
                    result = await _repair_json(client, model, system_prompt, text, schema)
                result.source_type = source_type  # type: ignore[assignment]
                if model != models[0] or attempt > 1:
                    logger.info("Gemini succeeded with model=%s attempt=%s", model, attempt)
                return result, model
            except Exception as exc:
                last_error = exc
                if not is_retryable_gemini_error(exc):
                    raise
                logger.warning(
                    "Gemini %s attempt %s/%s failed: %s",
                    model,
                    attempt,
                    len(RETRY_DELAYS_SEC),
                    exc,
                )
                if attempt < len(RETRY_DELAYS_SEC):
                    await asyncio.sleep(delay)
        logger.warning("Model %s exhausted retries, trying next fallback", model)

    if last_error is not None:
        raise last_error
    raise RuntimeError("Gemini extraction failed with no models configured")


async def _repair_json(
    client: genai.Client,
    model: str,
    system_prompt: str,
    broken_json: str,
    schema: dict,
) -> ExtractionResultV1:
    repair_prompt = (
        "Fix the following JSON so it matches the schema. Return only valid JSON.\n\n"
        f"{broken_json}"
    )
    response = await client.aio.models.generate_content(
        model=model,
        contents=repair_prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=schema,
            system_instruction=system_prompt,
        ),
    )
    if not response.text:
        raise RuntimeError("Repair pass returned empty response")
    return ExtractionResultV1.model_validate_json(response.text)
