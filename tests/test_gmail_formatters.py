from secondbrain.bot.formatters import format_confirmation_message, item_context_blurb
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1
from secondbrain.integrations.gmail import subject_from_ingestion_text


def test_subject_from_ingestion_text():
    text = "Subject: COL100 Quiz reminder\n\nBody here"
    assert subject_from_ingestion_text(text) == "COL100 Quiz reminder"
    assert subject_from_ingestion_text("no subject line") is None


def test_gmail_confirmation_shows_label_and_context():
    result = ExtractionResultV1(
        source_type="gmail",
        raw_summary="Department quiz schedule for CSE third year.",
        items=[
            ExtractionItemV1(
                kind="event",
                title="COL100 Quiz",
                category="quiz",
                ends_at="2026-06-12T09:00:00+05:30",
                venue="LH 114",
                summary="Closed-book quiz covering modules 1–3.",
                registration_url="https://forms.example/register",
                confidence=0.9,
            )
        ],
    )
    msg = format_confirmation_message(
        result,
        0.9,
        ingestion_channel="gmail",
        email_subject="Quiz next week",
    )
    assert "Picked up from Gmail" in msg
    assert "Quiz next week" in msg
    assert "Department quiz schedule" in msg
    assert "COL100 Quiz" in msg
    assert "modules 1–3" in msg or "modules 1" in msg
    assert "LH 114" in msg
    assert "forms.example" in msg
    assert "Register or apply" in msg


def test_item_context_prefers_summary():
    item = ExtractionItemV1(
        kind="event",
        title="Talk",
        category="other",
        summary="Guest lecture on ML systems.",
        evidence_quotes=["Friday 5pm"],
    )
    assert item_context_blurb(item) == "Guest lecture on ML systems."
