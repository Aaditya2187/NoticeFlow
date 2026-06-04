"""Smart weekly digest — opt-in; classic digest unchanged by default."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from secondbrain.bot.copy import divider, header, muted
from secondbrain.db.models.task import Task

TOKEN_RE = re.compile(r"\b[A-Z]{2,4}\d{3,4}\b")
WORD_RE = re.compile(r"[a-z0-9]{4,}")


def digest_mode_from_preferences(preferences: dict | None) -> str:
    prefs = preferences or {}
    mode = (prefs.get("digest_mode") or "classic").strip().lower()
    return mode if mode in ("classic", "smart") else "classic"


def _effective_start(task: Task) -> datetime | None:
    if task.starts_at:
        return task.starts_at
    if task.ends_at:
        return task.ends_at - timedelta(hours=1)
    return None


def _effective_end(task: Task) -> datetime | None:
    if task.ends_at:
        return task.ends_at
    if task.starts_at:
        return task.starts_at + timedelta(hours=1)
    return None


def find_conflict_pairs(tasks: list[Task], *, window_hours: float = 2.0) -> list[tuple[Task, Task]]:
    """Tasks whose deadline windows overlap within window_hours on the same local day."""
    window = timedelta(hours=window_hours)
    sorted_tasks = [t for t in tasks if _effective_end(t)]
    sorted_tasks.sort(key=lambda t: t.ends_at or t.starts_at)  # type: ignore[arg-type]

    pairs: list[tuple[Task, Task]] = []
    seen: set[tuple[str, str]] = set()
    for i, a in enumerate(sorted_tasks):
        a_end = _effective_end(a)
        a_start = _effective_start(a)
        if not a_end or not a_start:
            continue
        for b in sorted_tasks[i + 1 :]:
            b_start = _effective_start(b)
            b_end = _effective_end(b)
            if not b_start or not b_end:
                continue
            if a_start.astimezone(timezone.utc).date() != b_start.astimezone(timezone.utc).date():
                break
            if a_start <= b_end + window and b_start <= a_end + window:
                key = tuple(sorted((str(a.id), str(b.id))))
                if key not in seen:
                    seen.add(key)
                    pairs.append((a, b))
    return pairs


def tasks_due_within(tasks: list[Task], hours: int, *, now: datetime | None = None) -> list[Task]:
    now = now or datetime.now(timezone.utc)
    cutoff = now + timedelta(hours=hours)
    due: list[Task] = []
    for task in tasks:
        if task.ends_at and now <= task.ends_at <= cutoff:
            due.append(task)
    return due


def _tailor_tokens(context: str) -> set[str]:
    lowered = context.lower()
    tokens = set(WORD_RE.findall(lowered))
    tokens.update(m.group(0).lower() for m in TOKEN_RE.finditer(context))
    stop = {"interested", "ignore", "department", "tutorial", "group", "number"}
    return {t for t in tokens if t not in stop and len(t) >= 3}


def task_matches_tailor(task: Task, tailor_context: str) -> bool:
    if not tailor_context.strip():
        return False
    tags = task.metadata_.get("event_tags") or []
    haystack = " ".join(
        [
            task.title,
            task.category,
            task.venue or "",
            " ".join(str(v) for v in tags),
        ]
    ).lower()
    tokens = _tailor_tokens(tailor_context)
    if not tokens:
        return False
    hits = sum(1 for token in tokens if token in haystack)
    return hits >= 2 or any(re.search(rf"\b{re.escape(token)}\b", haystack) for token in tokens if len(token) >= 6)


def tailor_highlight_tasks(tasks: list[Task], tailor_context: str) -> list[Task]:
    if not tailor_context.strip():
        return []
    return [t for t in tasks if task_matches_tailor(t, tailor_context)]


def format_deadline_ist(dt: datetime, tz_name: str = "Asia/Kolkata") -> str:
    local = dt.astimezone(ZoneInfo(tz_name))
    return local.strftime("%a %d %b, %I:%M %p IST")


def format_smart_weekly_digest(
    tasks: list[Task],
    tz_name: str = "Asia/Kolkata",
    *,
    tailor_context: str = "",
    now: datetime | None = None,
) -> str:
    now = now or datetime.now(timezone.utc)
    if not tasks:
        return (
            f"{header('Smart week ahead')}\n"
            f"{divider()}\n"
            f"{muted('Nothing due in the next 7 days.')}"
        )

    due_24h = tasks_due_within(tasks, 24, now=now)
    registration_due = [
        t
        for t in tasks_due_within(tasks, 168, now=now)
        if (t.metadata_ or {}).get("item_role") == "registration"
    ]
    highlights = tailor_highlight_tasks(tasks, tailor_context)
    conflicts = find_conflict_pairs(tasks)

    lines = [
        header("Smart week ahead"),
        divider(),
        f"<b>{len(tasks)}</b> event{'s' if len(tasks) != 1 else ''} this week",
        "",
    ]

    if due_24h:
        lines.append("<b>Due in 24 hours</b>")
        for task in due_24h[:8]:
            when = format_deadline_ist(task.ends_at, tz_name) if task.ends_at else "Soon"
            lines.append(f"• <b>{task.title}</b> — {when}")
        lines.append("")

    if registration_due:
        lines.append("<b>Registration deadlines</b>")
        shown_reg = {t.id for t in due_24h}
        for task in registration_due[:6]:
            if task.id in shown_reg:
                continue
            when = format_deadline_ist(task.ends_at, tz_name) if task.ends_at else "Soon"
            lines.append(f"• <b>{task.title}</b> — {when}")
        lines.append("")

    if highlights:
        lines.append("<b>For you</b> <i>(/tailor profile)</i>")
        shown = {t.id for t in due_24h}
        for task in highlights[:6]:
            if task.id in shown:
                continue
            when = format_deadline_ist(task.ends_at, tz_name) if task.ends_at else "TBD"
            lines.append(f"• <b>{task.title}</b> — {when}")
        lines.append("")

    if conflicts:
        lines.append("<b>Schedule conflicts</b>")
        for a, b in conflicts[:5]:
            ta = format_deadline_ist(a.ends_at, tz_name) if a.ends_at else "?"
            tb = format_deadline_ist(b.ends_at, tz_name) if b.ends_at else "?"
            lines.append(f"• <b>{a.title}</b> ({ta})")
            lines.append(f"  ↔ <b>{b.title}</b> ({tb})")
        lines.append("")

    lines.append("<b>Full week</b>")
    for task in tasks[:15]:
        when = format_deadline_ist(task.ends_at, tz_name) if task.ends_at else "No date"
        lines.append(f"• {task.title} — {when}")
    if len(tasks) > 15:
        lines.append(f"<i>…and {len(tasks) - 15} more — /upcoming</i>")

    lines.append("")
    lines.append("/upcoming · /digest classic to use the simple digest")
    return "\n".join(lines)
