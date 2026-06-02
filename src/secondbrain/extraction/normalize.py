"""Parse and validate extracted dates."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import dateparser

from secondbrain.extraction.casual import enrich_casual_items
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def parse_iso_datetime(value: str, tz_name: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        dt = dateparser.parse(
            value,
            settings={
                "TIMEZONE": tz_name,
                "RETURN_AS_TIMEZONE_AWARE": True,
                "PREFER_DATES_FROM": "future",
            },
        )
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(tz_name))
    return dt.astimezone(timezone.utc)


def resolve_ends_at(item: ExtractionItemV1, overrides: dict[int, str] | None, index: int) -> datetime | None:
    if overrides and index in overrides:
        return parse_iso_datetime(overrides[index], item.timezone)
    if item.ends_at:
        return parse_iso_datetime(item.ends_at, item.timezone)
    if item.ends_at_resolution:
        return parse_iso_datetime(item.ends_at_resolution.recommended, item.timezone)
    return None


def score_item(item: ExtractionItemV1, ends_at_utc: datetime | None) -> float:
    score = item.confidence
    if not item.evidence_quotes:
        score -= 0.2
    if len(item.title.strip()) < 3:
        score -= 0.3
    if ends_at_utc:
        now = datetime.now(timezone.utc)
        if ends_at_utc < now:
            score = min(score, 0.2)
        delta_days = (ends_at_utc - now).days
        if delta_days > 365:
            score = min(score, 0.3)
    else:
        if item.kind in ("deadline", "task", "event"):
            score = min(score, 0.4)
    return max(0.0, min(1.0, score))


def _has_datetime(item: ExtractionItemV1) -> bool:
    if item.ends_at or item.starts_at:
        return True
    if item.ends_at_resolution and item.ends_at_resolution.recommended:
        return True
    return False


def _looks_like_keyword_item(item: ExtractionItemV1) -> bool:
    title = item.title.strip()
    if not title:
        return True
    words = title.split()
    if len(words) <= 1 and not _has_datetime(item) and not item.venue:
        return True
    if title.lower() in {"tbd", "na", "n/a", "topics", "syllabus", "venue"}:
        return True
    return False


def filter_event_items(result: ExtractionResultV1) -> ExtractionResultV1:
    """Keep only dated events; drop keyword-like rows and info-only lines."""
    kept: list[ExtractionItemV1] = []
    for item in result.items:
        if item.kind == "info_only":
            continue
        if not _has_datetime(item):
            continue
        if _looks_like_keyword_item(item):
            continue
        item.kind = "event"
        kept.append(item)
    result.items = kept
    return result


def apply_validation(
    result: ExtractionResultV1,
    *,
    source_text: str | None = None,
    received_at: datetime | None = None,
    tz_name: str = "Asia/Kolkata",
) -> tuple[ExtractionResultV1, float]:
    if source_text:
        result = enrich_casual_items(
            result,
            source_text,
            received_at=received_at,
            tz_name=tz_name,
        )
    result = filter_event_items(result)
    confidences: list[float] = []
    for idx, item in enumerate(result.items):
        ends = resolve_ends_at(item, None, idx)
        confidences.append(score_item(item, ends))
        item.confidence = confidences[-1]
    overall = min(confidences) if confidences else 0.0
    return result, overall
