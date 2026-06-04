"""Format Gmail sync status for Telegram."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from secondbrain.bot.copy import muted
from secondbrain.config import get_settings


def record_gmail_poll_checked(gmail_conf: dict) -> None:
    gmail_conf["last_checked_at"] = datetime.now(timezone.utc).isoformat()


def format_gmail_last_checked(gmail_conf: dict, tz_name: str = "Asia/Kolkata") -> str:
    raw = (gmail_conf.get("last_checked_at") or "").strip()
    if not raw:
        settings = get_settings()
        if not settings.enable_gmail_sync:
            return muted("Inbox not checked yet — set ENABLE_GMAIL_SYNC=true and run the worker.")
        return muted("Inbox not checked yet — worker polls every 5 minutes.")

    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local = dt.astimezone(ZoneInfo(tz_name))
        stamp = local.strftime("%a %d %b, %I:%M %p IST").lstrip("0")
        return muted(f"Last checked  {stamp}")
    except (TypeError, ValueError):
        return muted("Last checked  (time unavailable)")
