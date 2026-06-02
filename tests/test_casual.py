from datetime import datetime, timezone

from secondbrain.extraction.casual import (
    enrich_casual_items,
    normalize_casual_title,
    parse_date_from_text,
)
from secondbrain.extraction.normalize import apply_validation
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def test_normalize_qu9z():
    title, cat = normalize_casual_title("Qu9z", "other")
    assert title == "Quiz"
    assert cat == "quiz"


def test_parse_12th_june():
    received = datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
    dt = parse_date_from_text("quiz on 12th june", "Asia/Kolkata", received)
    assert dt is not None
    from zoneinfo import ZoneInfo

    local = dt.astimezone(ZoneInfo("Asia/Kolkata"))
    assert local.month == 6
    assert local.day == 12


def test_enrich_casual_one_liner():
    received = datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="event",
                title="quiz",
                category="other",
                confidence=0.5,
            )
        ],
    )
    enriched = enrich_casual_items(
        result,
        "quiz on 12th june",
        received_at=received,
        tz_name="Asia/Kolkata",
    )
    item = enriched.items[0]
    assert item.title == "Quiz"
    assert item.ends_at
    assert item.ends_at_resolution
    assert item.ends_at_resolution.recommended_label


def test_apply_validation_casual_pipeline():
    received = datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="deadline",
                title="Qu9z",
                category="quiz",
                confidence=0.9,
            )
        ],
    )
    validated, _ = apply_validation(
        result,
        source_text="Qu9z on 12th june",
        received_at=received,
        tz_name="Asia/Kolkata",
    )
    assert len(validated.items) == 1
    assert validated.items[0].title == "Quiz"
    assert validated.items[0].ends_at_resolution is not None
