from datetime import datetime, timezone

from secondbrain.extraction.normalize import apply_validation, parse_iso_datetime, resolve_ends_at
from secondbrain.extraction.schemas_v1 import (
    DateAlternative,
    EndsAtResolution,
    ExtractionItemV1,
    ExtractionResultV1,
)


def test_parse_iso_datetime_with_offset():
    dt = parse_iso_datetime("2026-05-28T23:59:00+05:30", "Asia/Kolkata")
    assert dt is not None
    assert dt.tzinfo == timezone.utc


def test_resolve_ends_at_prefers_resolution():
    item = ExtractionItemV1(
        kind="deadline",
        title="Quiz COL100",
        category="quiz",
        ends_at_resolution=EndsAtResolution(
            recommended="2026-05-28T18:29:00+00:00",
            recommended_label="Wed 28 May, 11:59 PM IST",
            confidence=0.9,
            is_ambiguous=False,
        ),
    )
    dt = resolve_ends_at(item, None, 0)
    assert dt is not None


def test_apply_validation_lowers_bad_items():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="deadline",
                title="X",
                category="quiz",
                confidence=0.9,
            )
        ],
    )
    validated, overall = apply_validation(result)
    assert overall == 0.0
    assert validated.items == []


def test_date_alternatives_in_schema():
    item = ExtractionItemV1(
        kind="deadline",
        title="Workshop",
        category="workshop",
        ends_at_resolution=EndsAtResolution(
            recommended="2026-04-03T12:30:00+00:00",
            recommended_label="3 Apr 2026",
            confidence=0.7,
            is_ambiguous=True,
            alternatives=[
                DateAlternative(
                    value="2026-03-04T12:30:00+00:00",
                    label="4 Mar 2026",
                    reason="MM/DD",
                )
            ],
        ),
    )
    options_count = 1 + len(item.ends_at_resolution.alternatives)  # type: ignore[union-attr]
    assert options_count == 2
