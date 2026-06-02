from __future__ import annotations

from datetime import timedelta

import httpx

from secondbrain.db.models.task import Task
from secondbrain.db.models.user import User
from secondbrain.db.repositories.calendar_mapping import CalendarMappingRepository

from secondbrain.integrations.google_oauth import refresh_access_token
from secondbrain.reminders.offsets import offsets_to_google_reminders

BASE_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"


class GoogleCalendarSync:
    def __init__(self, session) -> None:
        self._session = session
        self._mappings = CalendarMappingRepository(session)

    async def sync_task(self, user: User, task: Task) -> str:
        prefs = dict(user.preferences or {})
        calendar = dict(prefs.get("google_calendar") or {})
        if not calendar.get("enabled"):
            return "skipped:disabled"
        token = await self._ensure_access_token(calendar, user)
        calendar_id = calendar.get("calendar_id", "primary")
        payload = _event_payload(
            task,
            user.timezone,
            reminder_offsets=prefs.get("default_reminders"),
        )

        mapping = await self._mappings.get_for_task(task.id)
        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {token}"}
            if mapping is None:
                url = BASE_EVENTS_URL.format(calendar_id=calendar_id)
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                event_id = response.json().get("id")
                if not event_id:
                    raise RuntimeError("Google Calendar response missing event id")
                await self._mappings.upsert_for_task(
                    user_id=user.id,
                    task_id=task.id,
                    provider_event_id=event_id,
                )
                return "created"

            url = f"{BASE_EVENTS_URL.format(calendar_id=calendar_id)}/{mapping.provider_event_id}"
            response = await client.patch(url, headers=headers, json=payload)
            response.raise_for_status()
            return "updated"

    async def delete_task_event(self, user: User, task: Task) -> str:
        prefs = dict(user.preferences or {})
        calendar = dict(prefs.get("google_calendar") or {})
        if not calendar.get("enabled"):
            return "skipped:disabled"
        mapping = await self._mappings.get_for_task(task.id)
        if mapping is None:
            return "skipped:not_mapped"

        token = await self._ensure_access_token(calendar, user)
        calendar_id = calendar.get("calendar_id", "primary")
        url = f"{BASE_EVENTS_URL.format(calendar_id=calendar_id)}/{mapping.provider_event_id}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.delete(url, headers={"Authorization": f"Bearer {token}"})
            if response.status_code not in (200, 204, 404):
                response.raise_for_status()
        await self._mappings.delete_for_task(task.id)
        return "deleted"

    async def _ensure_access_token(self, calendar: dict, user: User) -> str:
        token = calendar.get("access_token", "")
        if token:
            return token

        refresh_token = calendar.get("refresh_token", "")
        if not refresh_token:
            raise RuntimeError("Google calendar is connected without usable access credentials")

        data = await refresh_access_token(refresh_token)
        token = data.get("access_token", "")
        if not token:
            raise RuntimeError("Google token refresh failed")
        calendar["access_token"] = token
        prefs = dict(user.preferences or {})
        prefs["google_calendar"] = calendar
        user.preferences = prefs
        return token


def _event_times(task: Task) -> tuple:
    """Return (start, end) UTC datetimes for Google Calendar (end must be after start)."""
    if task.ends_at is None and task.starts_at is None:
        raise RuntimeError("Task has no datetime for calendar sync")

    if task.starts_at and task.ends_at:
        start_dt = task.starts_at
        end_dt = task.ends_at
    elif task.ends_at:
        end_dt = task.ends_at
        start_dt = task.starts_at or (end_dt - timedelta(hours=1))
    else:
        start_dt = task.starts_at
        end_dt = start_dt + timedelta(hours=1)

    if end_dt <= start_dt:
        end_dt = start_dt + timedelta(hours=1)
    return start_dt, end_dt


def _event_payload(
    task: Task,
    tz_name: str,
    *,
    reminder_offsets: list[str] | None = None,
) -> dict:
    start_dt, end_dt = _event_times(task)
    description_parts = []
    if task.action_required:
        description_parts.append(task.action_required)
    if task.registration_url:
        description_parts.append(task.registration_url)
    payload: dict = {
        "summary": task.title,
        "location": task.venue or "",
        "description": "\n".join(description_parts).strip(),
        "start": {"dateTime": start_dt.isoformat(), "timeZone": tz_name},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": tz_name},
        "reminders": offsets_to_google_reminders(reminder_offsets),
    }
    return payload
