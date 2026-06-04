"""Format /upcoming schedule — filters, day groups, category sections."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from secondbrain.db.models.task import Task
from html import escape

from secondbrain.bot.copy import detail_line, divider, header, muted
from secondbrain.domain.task_semantics import (
    SEMANTIC_ICONS,
    SEMANTIC_LABELS,
    infer_semantic_category,
    semantic_filter_counts,
    task_matches_filter,
    type_display_order,
)

IST = ZoneInfo("Asia/Kolkata")
MAX_LINES = 22

CATEGORY_FILTERS: dict[str, tuple[str, list[str] | None]] = {
    "all": ("All", None),
    "quiz": ("Quizzes", ["quiz"]),
    "asg": ("Assignments", ["assignment"]),
    "exam": ("Exams", ["exam"]),
    "hack": ("Comps", ["hackathon"]),
    "wks": ("Workshops", ["workshop"]),
    "club": ("Clubs", ["club"]),
    "form": ("Forms", ["form", "meeting"]),
    "oth": ("Other", ["internship", "other"]),
}

VIEW_TIMELINE = "time"
VIEW_BY_TYPE = "type"


def parse_upcoming_callback(data: str) -> tuple[str, str, str] | None:
    parts = data.split(":")
    if len(parts) != 4 or parts[0] != "upc":
        return None
    range_key, cat_key, view_key = parts[1], parts[2], parts[3]
    if range_key not in ("2w", "1m", "all"):
        return None
    if cat_key not in CATEGORY_FILTERS:
        return None
    if view_key not in (VIEW_TIMELINE, VIEW_BY_TYPE):
        return None
    return range_key, cat_key, view_key


def filter_tasks(tasks: list[Task], cat_key: str) -> list[Task]:
    return [t for t in tasks if task_matches_filter(t, cat_key)]


def category_counts(tasks: list[Task]) -> dict[str, int]:
    return semantic_filter_counts(tasks)


def _sort_key(task: Task) -> datetime:
    if task.ends_at:
        return task.ends_at
    if task.starts_at:
        return task.starts_at
    return datetime.max.replace(tzinfo=timezone.utc)


def _day_heading(dt: datetime, now_local: datetime) -> str:
    local = dt.astimezone(IST)
    d = local.date()
    today = now_local.date()
    if d == today:
        return "Today"
    if d == today + timedelta(days=1):
        return "Tomorrow"
    return local.strftime("%a %d %b")


def _time_only(dt: datetime) -> str:
    return dt.astimezone(IST).strftime("%I:%M %p").lstrip("0")


def _compact_title(title: str, max_len: int = 36) -> str:
    t = title.strip()
    if len(t) <= max_len:
        return t
    return t[: max_len - 1] + "…"


def _task_line(task: Task, *, show_date: bool = True) -> str:
    sem = infer_semantic_category(task)
    icon = SEMANTIC_ICONS.get(sem, "📌")
    title = _compact_title(task.title)
    if task.ends_at and show_date:
        when = _time_only(task.ends_at)
        line = f"  {icon} <b>{when}</b> · {title}"
    elif task.ends_at:
        line = f"  {icon} {title}"
    else:
        line = f"  {icon} {title}"
    if task.venue and len(line) < 80:
        venue = _compact_title(task.venue, 28)
        line += f"\n{detail_line('Where', escape(venue))}"
    return line


def format_upcoming_message(
    tasks: list[Task],
    *,
    range_label: str,
    cat_key: str,
    view_key: str,
    tz_name: str = "Asia/Kolkata",
) -> str:
    del tz_name
    filtered = filter_tasks(tasks, cat_key)
    filtered.sort(key=_sort_key)

    cat_label = CATEGORY_FILTERS[cat_key][0]
    view_label = "Soonest first" if view_key == VIEW_TIMELINE else "By type"

    if not filtered:
        return (
            f"{header('Your schedule')}\n"
            f"{divider()}\n"
            f"No <b>{cat_label.lower()}</b> in the next <b>{range_label}</b>.\n\n"
            f"{muted('Try another filter or range below.')}"
        )

    total = len(filtered)
    shown = min(total, MAX_LINES)
    truncated = total > shown

    lines = [
        header("Your schedule"),
        divider(),
        f"<b>{range_label}</b>  ·  <b>{cat_label}</b>  ·  {view_label}",
        muted(f"{total} event{'s' if total != 1 else ''}"),
        "",
    ]

    display = filtered[:shown]

    if view_key == VIEW_BY_TYPE:
        groups: dict[str, list[Task]] = defaultdict(list)
        for task in display:
            groups[infer_semantic_category(task)].append(task)
        for sem in type_display_order():
            bucket = groups.get(sem)
            if not bucket:
                continue
            label = SEMANTIC_LABELS.get(sem, sem.title())
            icon = SEMANTIC_ICONS.get(sem, "📌")
            lines.append(f"<b>{icon} {label}</b> ({len(bucket)})")
            for task in sorted(bucket, key=_sort_key):
                lines.append(_task_line(task, show_date=True))
            lines.append("")
    else:
        now_local = datetime.now(IST)
        current_day: str | None = None
        for task in display:
            if not task.ends_at:
                lines.append(_task_line(task))
                continue
            heading = _day_heading(task.ends_at, now_local)
            if heading != current_day:
                current_day = heading
                lines.append(f"<b>{heading}</b>")
            lines.append(_task_line(task, show_date=True))

    if truncated:
        lines.append(muted(f"Showing {shown} of {total} — narrow with filters."))
    lines.append("")
    lines.append(muted("Adjust range, type, or view below."))
    return "\n".join(lines).strip()
