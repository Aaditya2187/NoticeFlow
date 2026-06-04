"""Manual date correction on the notice review card."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from secondbrain.extraction.casual import format_human_ist, parse_date_from_text
from secondbrain.extraction.schemas_v1 import EndsAtResolution, ExtractionItemV1

_DATE_HINT_RE = re.compile(
    r"^(?:>>>|hint:)\s*date\s*(?:(\d+)\s*[:=\-]\s*)?(.+)$",
    re.IGNORECASE,
)
_ITEM_PREFIX_RE = re.compile(r"^(\d+)\s*[:=\-]\s*(.+)$", re.IGNORECASE)

_CORRECTION_CUE_RE = re.compile(
    r"\b("
    r"actually|instead|rather|correction|correct\s+date|change\s+to|"
    r"meant|i\s+meant|no\s+wait|wait\s+no|sorry|oops|"
    r"day\s+after\s+tomorrow|day\s+after\s+tmrw|overmorrow"
    r")\b",
    re.IGNORECASE,
)

_RELATIVE_DATE_RE = re.compile(
    r"\b("
    r"tomorrow|tmrw|tmr|today|tonight|"
    r"day\s+after\s+tomorrow|day\s+after\s+tmrw|overmorrow|"
    r"next\s+(?:mon|tue|wed|thu|fri|sat|sun)\w*|"
    r"this\s+(?:mon|tue|wed|thu|fri|sat|sun)\w*|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    r")\b",
    re.IGNORECASE,
)


def looks_like_date_correction(text: str) -> bool:
    """Short follow-up that only fixes the date on a recent review card."""
    stripped = text.strip()
    if not stripped or stripped.startswith("/"):
        return False
    if len(stripped) > 120:
        return False
    if _CORRECTION_CUE_RE.search(stripped):
        return True
    if _DATE_HINT_RE.match(stripped):
        return True
    if _ITEM_PREFIX_RE.match(stripped):
        return True
    # Bare relative date phrase (e.g. "day after tomorrow", "next friday 5pm")
    if len(stripped.split()) <= 8 and _RELATIVE_DATE_RE.search(stripped):
        return True
    if len(stripped.split()) <= 6 and parse_date_from_text(
        stripped, "Asia/Kolkata", datetime.now(timezone.utc)
    ):
        return True
    return False


def parse_date_edit_message(text: str, tz_name: str) -> tuple[int | None, str]:
    """Return (1-based item number or None, date text)."""
    stripped = text.strip()
    hint = _DATE_HINT_RE.match(stripped)
    if hint:
        item_num = int(hint.group(1)) if hint.group(1) else None
        return item_num, hint.group(2).strip()

    item_match = _ITEM_PREFIX_RE.match(stripped)
    if item_match and parse_date_from_text(item_match.group(2), tz_name, None):
        return int(item_match.group(1)), item_match.group(2).strip()

    return None, stripped


def parse_manual_date(
    text: str,
    tz_name: str,
    received_at: datetime | None = None,
) -> datetime | None:
    _, date_text = parse_date_edit_message(text, tz_name)
    if not date_text:
        return None
    base = received_at or datetime.now(timezone.utc)
    return parse_date_from_text(date_text, tz_name, base)


def apply_manual_date(item: ExtractionItemV1, dt_utc: datetime, tz_name: str) -> None:
    local = dt_utc.astimezone(ZoneInfo(tz_name))
    iso_local = local.isoformat()
    label = format_human_ist(dt_utc, tz_name)
    item.ends_at = iso_local
    item.ends_at_resolution = EndsAtResolution(
        recommended=iso_local,
        recommended_label=label,
        confidence=1.0,
        is_ambiguous=False,
    )


def resolve_edit_item_index(
    item_num: int | None,
    pending_item_idx: int | None,
    visible_indices: list[int],
) -> int | None:
    if pending_item_idx is not None:
        return pending_item_idx
    if item_num is not None and visible_indices:
        if 1 <= item_num <= len(visible_indices):
            return visible_indices[item_num - 1]
    if len(visible_indices) == 1:
        return visible_indices[0]
    return None


def ui_pending_date_edit(ui: dict) -> int | None:
    value = ui.get("date_edit_item")
    return int(value) if value is not None else None


def ui_set_pending_date_edit(ui: dict, item_idx: int | None) -> dict:
    ui = dict(ui)
    if item_idx is None:
        ui.pop("date_edit_item", None)
    else:
        ui["date_edit_item"] = item_idx
    return ui


def ui_confirmation_message_id(ui: dict) -> int | None:
    value = ui.get("confirm_message_id")
    return int(value) if value is not None else None


def ui_set_confirmation_message_id(ui: dict, message_id: int | None) -> dict:
    ui = dict(ui)
    if message_id is None:
        ui.pop("confirm_message_id", None)
    else:
        ui["confirm_message_id"] = message_id
    return ui
