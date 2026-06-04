import pytest

from secondbrain.extraction.gmail_screen import (
    _heuristic_core_academic,
    _looks_like_campus_mail,
    should_ingest_gmail_email,
)
from secondbrain.db.models.user import User


def test_heuristic_picks_assignment_without_quiz_in_subject():
    assert _heuristic_core_academic(
        "Department notice",
        "Please submit Problem Set 3 by Friday 11:59 PM on Moodle.",
    )


def test_heuristic_picks_course_code_in_body():
    assert _heuristic_core_academic(
        "Fwd: schedule",
        "COL100 tutorial moved to LH 114 on 12 June.",
    )


def test_heuristic_rejects_generic_newsletter():
    assert not _heuristic_core_academic(
        "Monthly alumni newsletter",
        "Read about our graduates and donate today.",
    )


def test_campus_hint():
    assert _looks_like_campus_mail("IIT Delhi fest", "Registration opens Monday")


@pytest.mark.asyncio
async def test_no_api_skips_non_campus(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    from secondbrain.config import get_settings

    get_settings.cache_clear()
    user = User(telegram_id=1, preferences={})
    ingest, reason = await should_ingest_gmail_email(
        subject="Buy sneakers 50% off",
        body="Limited time offer at our online store today only.",
        user=user,
    )
    get_settings.cache_clear()
    assert ingest is False
    assert "no_api" in reason
