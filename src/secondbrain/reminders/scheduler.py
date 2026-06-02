"""Compute reminder fire_at times from task deadlines."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from secondbrain.db.models.task import Task

_OFFSET_RE = re.compile(r"^-(?P<num>\d+)(?P<unit>h|m|d)$")
MORNING_HOUR = 8
MORNING_CUTOFF_HOUR = 10


def _parse_offset(offset: str, ends_at_utc: datetime) -> datetime | None:
    match = _OFFSET_RE.match(offset.strip())
    if not match:
        return None
    num = int(match.group("num"))
    unit = match.group("unit")
    if unit == "h":
        delta = timedelta(hours=num)
    elif unit == "m":
        delta = timedelta(minutes=num)
    else:
        delta = timedelta(days=num)
    return ends_at_utc - delta


def _morning_of(ends_at_utc: datetime, tz_name: str) -> datetime | None:
    tz = ZoneInfo(tz_name)
    local = ends_at_utc.astimezone(tz)
    if local.hour < MORNING_CUTOFF_HOUR:
        return None
    morning_local = datetime.combine(local.date(), time(MORNING_HOUR, 0), tzinfo=tz)
    return morning_local.astimezone(timezone.utc)


def build_reminder_schedule(
    task: Task,
    *,
    user_timezone: str,
    preference_offsets: list[str] | None = None,
    include_morning_of: bool = True,
    now: datetime | None = None,
) -> list[tuple[str, datetime]]:
    """Return list of (template, fire_at_utc) for pending reminders."""
    if task.ends_at is None:
        return []

    now = now or datetime.now(timezone.utc)
    ends_at = task.ends_at
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=timezone.utc)

    offsets = preference_offsets or ["-24h", "-2h"]
    schedule: list[tuple[str, datetime]] = []

    for offset in offsets:
        fire_at = _parse_offset(offset, ends_at)
        if fire_at and fire_at > now:
            template = f"before_{offset.lstrip('-')}"
            schedule.append((template, fire_at))

    if include_morning_of:
        morning = _morning_of(ends_at, user_timezone)
        if morning and morning > now:
            schedule.append(("morning_of", morning))

    # Deduplicate by fire_at (within 60s)
    seen: set[int] = set()
    unique: list[tuple[str, datetime]] = []
    for template, fire_at in sorted(schedule, key=lambda x: x[1]):
        key = int(fire_at.timestamp()) // 60
        if key in seen:
            continue
        seen.add(key)
        unique.append((template, fire_at))
    return unique
