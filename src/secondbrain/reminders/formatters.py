"""Format reminder and digest Telegram messages."""

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from secondbrain.bot.copy import detail_line, divider, header, muted
from secondbrain.branding import APP_NAME
from secondbrain.db.models.task import Task


def format_deadline_ist(dt: datetime, tz_name: str = "Asia/Kolkata") -> str:
    local = dt.astimezone(ZoneInfo(tz_name))
    return local.strftime("%a %d %b, %I:%M %p IST")


def format_reminder_message(task: Task, template: str, tz_name: str) -> str:
    if not task.ends_at:
        due = muted("soon")
    else:
        due = escape(format_deadline_ist(task.ends_at, tz_name))

    if template.startswith("before_"):
        label = template.replace("before_", "").replace("h", " hours").replace("m", " min")
        title = header(f"Due in ~{label}")
    elif template == "morning_of":
        title = header("Due today")
    elif template == "snooze":
        title = header("Reminder")
    else:
        title = header("Reminder")

    lines = [
        title,
        divider(),
        f"<b>{escape(task.title)}</b>",
        detail_line("When", due),
    ]
    if task.venue:
        lines.append(detail_line("Where", escape(task.venue)))
    return "\n".join(lines)


def format_weekly_digest(tasks: list[Task], tz_name: str = "Asia/Kolkata") -> str:
    if not tasks:
        return (
            f"{header('Your week ahead')}\n"
            f"{divider()}\n"
            f"{muted(f'Nothing due in the next 7 days. ({APP_NAME})')}"
        )

    lines = [
        header("Your week ahead"),
        divider(),
        f"<b>{len(tasks)}</b> deadline{'s' if len(tasks) != 1 else ''} this week",
        "",
    ]
    for task in tasks:
        date_str = (
            escape(format_deadline_ist(task.ends_at, tz_name)) if task.ends_at else "No date"
        )
        lines.append(f"  · <b>{escape(task.title)}</b>  —  {date_str}")
    lines.append("")
    lines.append(muted("/upcoming · send more notices anytime"))
    return "\n".join(lines)
