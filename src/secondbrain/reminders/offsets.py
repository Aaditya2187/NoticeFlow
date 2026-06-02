"""Parse user reminder offset strings (-24h, -2h) for schedules and Google Calendar."""

from __future__ import annotations

import re

_OFFSET_RE = re.compile(r"^-(?P<num>\d+)(?P<unit>h|m|d)$", re.IGNORECASE)

# Aligned with Telegram defaults; used when user prefs omit overrides.
DEFAULT_REMINDER_OFFSETS = ["-24h", "-2h"]


def offset_to_minutes_before(offset: str) -> int | None:
    """Convert '-24h' / '-2h' / '-1d' to minutes before event start for Google Calendar."""
    match = _OFFSET_RE.match((offset or "").strip())
    if not match:
        return None
    num = int(match.group("num"))
    unit = match.group("unit").lower()
    if unit == "h":
        return num * 60
    if unit == "m":
        return num
    return num * 24 * 60


def offsets_to_google_reminders(offsets: list[str] | None) -> dict:
    """Build Google Calendar reminders block (max 5 popups)."""
    raw = offsets if offsets else DEFAULT_REMINDER_OFFSETS
    minutes_values: list[int] = []
    for offset in raw:
        minutes = offset_to_minutes_before(offset)
        if minutes is not None and minutes > 0:
            minutes_values.append(minutes)

    unique = sorted(set(minutes_values), reverse=True)[:5]
    if not unique:
        return {"useDefault": True}

    return {
        "useDefault": False,
        "overrides": [{"method": "popup", "minutes": m} for m in unique],
    }
