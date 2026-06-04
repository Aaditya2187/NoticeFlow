"""Post-process casual / typo-heavy extractions."""

from __future__ import annotations

import re
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import dateparser

from secondbrain.extraction.schemas_v1 import (
    EndsAtResolution,
    ExtractionItemV1,
    ExtractionResultV1,
)

# Whole-title aliases (lowercase key → display title)
TITLE_ALIASES: dict[str, str] = {
    "qu9z": "Quiz",
    "quz": "Quiz",
    "qz": "Quiz",
    "quizz": "Quiz",
    "asgn": "Assignment",
    "assignmnt": "Assignment",
    "assign": "Assignment",
    "hw": "Assignment",
    "h/w": "Assignment",
    "exam": "Exam",
    "exm": "Exam",
    "midsem": "Mid-sem Exam",
    "endsem": "End-sem Exam",
    "viva": "Viva",
    "ws": "Workshop",
    "lab": "Lab Session",
}

# If title matches alias prefix, infer category when generic
ALIAS_CATEGORY: dict[str, str] = {
    "Quiz": "quiz",
    "Assignment": "assignment",
    "Exam": "exam",
    "Mid-sem Exam": "exam",
    "End-sem Exam": "exam",
    "Viva": "exam",
    "Workshop": "workshop",
    "Lab Session": "workshop",
}

_DATE_HINT_RE = re.compile(
    r"(?:on|by|@|\-|–)?\s*"
    r"("
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
    r"|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?"
    r"|tomorrow|tmrw|tmr|today|tonight"
    r"|day\s+after\s+tomorrow|day\s+after\s+tmrw|overmorrow"
    r"|next\s+(?:mon|tue|wed|thu|fri|sat|sun)\w*"
    r"|this\s+(?:mon|tue|wed|thu|fri|sat|sun)\w*"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)"
    r")",
    re.IGNORECASE,
)


def format_human_ist(dt: datetime, tz_name: str = "Asia/Kolkata") -> str:
    local = dt.astimezone(ZoneInfo(tz_name))
    return local.strftime("%a %d %b, %I:%M %p IST").replace(" 0", " ")


def _dateparser_settings(tz_name: str, received_at: datetime | None) -> dict:
    settings: dict = {
        "TIMEZONE": tz_name,
        "RETURN_AS_TIMEZONE_AWARE": True,
        "PREFER_DATES_FROM": "future",
        "PREFER_DAY_OF_MONTH": "first",
    }
    if received_at:
        settings["RELATIVE_BASE"] = received_at.astimezone(ZoneInfo(tz_name))
    return settings


def parse_date_from_text(text: str, tz_name: str, received_at: datetime | None) -> datetime | None:
    if not text or not text.strip():
        return None
    settings = _dateparser_settings(tz_name, received_at)
    dt = dateparser.parse(text.strip(), settings=settings)
    if dt is None:
        match = _DATE_HINT_RE.search(text)
        if match:
            dt = dateparser.parse(match.group(1), settings=settings)
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(tz_name))
    return dt.astimezone(timezone.utc)


def normalize_casual_title(title: str, category: str) -> tuple[str, str]:
    """Return (clean_title, possibly_updated_category)."""
    raw = title.strip()
    if not raw:
        return raw, category

    key = re.sub(r"[^a-z0-9/]", "", raw.lower())
    if key in TITLE_ALIASES:
        proper = TITLE_ALIASES[key]
        cat = ALIAS_CATEGORY.get(proper, category)
        return proper, cat

    # "quiz on 12th" → strip trailing date junk for title
    cleaned = re.sub(
        r"\s+(on|by|@|-)\s+(\d|tomorrow|tmrw|next|this).*$",
        "",
        raw,
        flags=re.IGNORECASE,
    ).strip()
    if cleaned:
        key2 = re.sub(r"[^a-z0-9/]", "", cleaned.lower())
        if key2 in TITLE_ALIASES:
            proper = TITLE_ALIASES[key2]
            return proper, ALIAS_CATEGORY.get(proper, category)
        if len(cleaned) <= 24 and cleaned.isascii():
            # Title-case short casual names: "quiz" → "Quiz"
            if cleaned.islower() or cleaned.isupper():
                return cleaned.title(), category
            return cleaned, category

    return raw, category


def _fill_datetime(
    item: ExtractionItemV1,
    dt_utc: datetime,
    tz_name: str,
    *,
    confidence: float = 0.85,
) -> None:
    local = dt_utc.astimezone(ZoneInfo(tz_name))
    iso_local = local.isoformat()
    label = format_human_ist(dt_utc, tz_name)
    item.ends_at = iso_local
    if not item.starts_at:
        # Default start = same moment for point events
        item.starts_at = iso_local
    item.ends_at_resolution = EndsAtResolution(
        recommended=iso_local,
        recommended_label=label,
        confidence=confidence,
        is_ambiguous=False,
    )


def enrich_casual_items(
    result: ExtractionResultV1,
    source_text: str,
    *,
    received_at: datetime | None,
    tz_name: str = "Asia/Kolkata",
) -> ExtractionResultV1:
    """Fix typos and backfill dates from casual one-liners when the model missed them."""
    source = (source_text or "").strip()
    for item in result.items:
        title, cat = normalize_casual_title(item.title, item.category)
        item.title = title
        item.category = cat  # type: ignore[assignment]

        has_dt = bool(
            item.ends_at
            or item.starts_at
            or (item.ends_at_resolution and item.ends_at_resolution.recommended)
        )

        search_parts = [item.title, source, " ".join(item.evidence_quotes)]
        blob = " ".join(p for p in search_parts if p)

        if not has_dt:
            dt = parse_date_from_text(blob, tz_name, received_at)
            if dt:
                _fill_datetime(item, dt, tz_name, confidence=0.82)
                if source and source not in item.evidence_quotes:
                    item.evidence_quotes.append(source[:200])
        elif item.ends_at and not (item.ends_at_resolution and item.ends_at_resolution.recommended_label):
            parsed = parse_date_from_text(item.ends_at, tz_name, received_at)
            if parsed:
                _fill_datetime(item, parsed, tz_name, confidence=item.confidence or 0.8)

        # End-of-day default if parsed date is midnight and text has no time
        if item.ends_at and "23:59" not in item.ends_at and item.category in ("assignment", "quiz"):
            local = datetime.fromisoformat(item.ends_at.replace("Z", "+00:00")).astimezone(ZoneInfo(tz_name))
            if local.hour == 0 and local.minute == 0 and not re.search(r"\d{1,2}:\d{2}|\d{1,2}\s*(am|pm)", blob, re.I):
                eod = datetime.combine(local.date(), time(23, 59), tzinfo=ZoneInfo(tz_name))
                _fill_datetime(item, eod.astimezone(timezone.utc), tz_name)

    return result
