"""Format reminder and digest Telegram messages."""

from datetime import datetime
from zoneinfo import ZoneInfo

from secondbrain.branding import APP_NAME
from secondbrain.db.models.task import Task


def format_deadline_ist(dt: datetime, tz_name: str = "Asia/Kolkata") -> str:
    local = dt.astimezone(ZoneInfo(tz_name))
    return local.strftime("%a %d %b, %I:%M %p IST")


def format_reminder_message(task: Task, template: str, tz_name: str) -> str:
    if not task.ends_at:
        due = "soon"
    else:
        due = format_deadline_ist(task.ends_at, tz_name)

    if template.startswith("before_"):
        label = template.replace("before_", "").replace("h", " hours").replace("m", " min")
        header = f"⏰ Due in ~{label}"
    elif template == "morning_of":
        header = "⏰ Due today"
    elif template == "snooze":
        header = "⏰ Reminder (snoozed)"
    else:
        header = "⏰ Reminder"

    lines = [
        header,
        f"<b>{task.title}</b>",
        f"📅 {due}",
    ]
    if task.venue:
        lines.append(f"📍 {task.venue}")
    return "\n".join(lines)


def format_weekly_digest(tasks: list[Task], tz_name: str = "Asia/Kolkata") -> str:
    if not tasks:
        return (
            f"📅 <b>Your week ahead</b> ({APP_NAME})\n\n"
            "Light week — nothing due in the next 7 days."
        )

    lines = [
        f"📅 <b>Your week ahead</b> ({APP_NAME})\n",
        f"<b>{len(tasks)}</b> deadline(s) this week:\n",
    ]
    for task in tasks:
        date_str = format_deadline_ist(task.ends_at, tz_name) if task.ends_at else "No date"
        lines.append(f"• <b>{task.title}</b> — {date_str}")
    lines.append("\n/upcoming · send more notices anytime")
    return "\n".join(lines)
