from secondbrain.bot.formatters import format_confirmation_message
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def test_format_empty_items():
    msg = format_confirmation_message(ExtractionResultV1(source_type="plain_text"), 0.0)
    assert "no dated events" in msg.lower()


def test_format_with_item():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="deadline",
                title="Assignment 3",
                category="assignment",
                confidence=0.85,
                evidence_quotes=["Due 28 May"],
            )
        ],
        raw_summary="One assignment deadline",
    )
    msg = format_confirmation_message(result, 0.85)
    assert "Assignment 3" in msg
    assert "1" in msg
    assert "Notice review" in msg
