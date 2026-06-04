"""Gmail pre-screen: broad fetch, intelligent ingest decision before full extraction."""

from __future__ import annotations

import asyncio
import logging
import re
from functools import lru_cache
from pathlib import Path

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from secondbrain.config import get_settings
from secondbrain.db.models.user import User
from secondbrain.domain.user_profile import build_extraction_context, get_tailor
from secondbrain.extraction.gemini_client import get_gemini_client, is_retryable_gemini_error, model_chain

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"
GMAIL_SCREEN_VERSION = "gmail_screen_v1"

# Course-style codes, assessment language, due dates in body (not subject-only).
_CORE_ACADEMIC_RE = re.compile(
    r"\b("
    r"assignment|assignments|homework|problem\s*set|pset|submission|submit\s+by|"
    r"quiz|quizzes|exam|exams|mid[\s-]?sem|end[\s-]?sem|endsem|"
    r"test|viva|evaluation|graded|marks|"
    r"tutorial|tutorials|lab\s+session|lecture|class\s+test|"
    r"course\s+project|term\s+project|"
    r"deadline|due\s+date|due\s+on|due\s+by|"
    r"course\s+code|"
    r"[A-Z]{2,4}\s?\d{3,4}[A-Z]?"
    r")\b",
    re.IGNORECASE,
)

_IITD_SENDER_HINTS = ("iitd.ac.in", "iitd", "iit delhi")


class GmailScreenResult(BaseModel):
    should_ingest: bool
    reason: str = Field(default="", max_length=200)


@lru_cache
def load_gmail_screen_prompt() -> str:
    return (_PROMPTS_DIR / f"{GMAIL_SCREEN_VERSION}.txt").read_text(encoding="utf-8")


def _heuristic_core_academic(subject: str, body: str) -> bool:
    combined = f"{subject}\n{body}"
    return bool(_CORE_ACADEMIC_RE.search(combined))


def _looks_like_campus_mail(subject: str, body: str) -> bool:
    text = f"{subject}\n{body}".lower()
    if any(h in text for h in _IITD_SENDER_HINTS):
        return True
    campus = (
        "iit delhi",
        "iitd",
        "department",
        "student",
        "campus",
        "hostel",
        "semester",
    )
    return any(c in text for c in campus)


def _build_screen_user_prompt(
    *,
    subject: str,
    body: str,
    user_context: str | None,
) -> str:
    parts = [
        f"subject: {subject[:500]}",
        f"\n--- EMAIL BODY ---\n{body[:8000]}",
    ]
    if user_context:
        parts.insert(0, f"--- USER BACKGROUND ---\n{user_context}\n")
    else:
        parts.insert(
            0,
            "--- USER BACKGROUND ---\n(not set — use campus-relevance rules for optional events)\n",
        )
    return "\n".join(parts)


async def _screen_with_gemini(
    *,
    subject: str,
    body: str,
    user_context: str | None,
) -> GmailScreenResult:
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    system_prompt = load_gmail_screen_prompt()
    user_prompt = _build_screen_user_prompt(subject=subject, body=body, user_context=user_context)
    schema = GmailScreenResult.model_json_schema()
    config = types.GenerateContentConfig(
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=schema,
        system_instruction=system_prompt,
    )

    last_error: BaseException | None = None
    for model in model_chain():
        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents=user_prompt,
                config=config,
            )
            if not response.text:
                raise RuntimeError("Empty Gmail screen response")
            return GmailScreenResult.model_validate_json(response.text)
        except Exception as exc:
            last_error = exc
            if not is_retryable_gemini_error(exc):
                raise
            logger.warning("Gmail screen retry on %s: %s", model, exc)
            await asyncio.sleep(2)
    if last_error:
        raise last_error
    raise RuntimeError("Gmail screen failed")


async def should_ingest_gmail_email(
    *,
    subject: str,
    body: str,
    user: User,
) -> tuple[bool, str]:
    """
    Return (ingest, reason).
    Core academics always pass; any other dated event uses tailor + email content via Gemini.
    """
    if _heuristic_core_academic(subject, body):
        return True, "core_academic"

    settings = get_settings()
    if not settings.gemini_api_key:
        # No API: allow campus-looking mail, skip the rest
        if _looks_like_campus_mail(subject, body):
            return True, "campus_heuristic_no_api"
        return False, "no_api_not_core_academic"

    user_context = build_extraction_context(user)
    try:
        result = await _screen_with_gemini(
            subject=subject,
            body=body,
            user_context=user_context,
        )
        if result.should_ingest:
            return True, result.reason or "llm_match"
        return False, result.reason or "llm_skip"
    except Exception as exc:
        logger.warning("Gmail screen failed, fail-open for safety: %s", exc)
        profile = get_tailor(user)
        if profile.is_configured() and _looks_like_campus_mail(subject, body):
            return True, "screen_error_fail_open"
        if _heuristic_core_academic(subject, body):
            return True, "screen_error_core"
        return False, "screen_error"
