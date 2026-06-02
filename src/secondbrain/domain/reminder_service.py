import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.queue import enqueue_calendar_sync
from secondbrain.config import get_settings
from secondbrain.db.models.task import Task
from secondbrain.db.models.user import User
from secondbrain.db.repositories.reminder import ReminderRepository
from secondbrain.db.repositories.task import TaskRepository
from secondbrain.domain.user_profile import get_tailor
from secondbrain.reminders.formatters import format_weekly_digest
from secondbrain.reminders.scheduler import build_reminder_schedule
from secondbrain.reminders.smart_digest import (
    digest_mode_from_preferences,
    format_smart_weekly_digest,
)


class ReminderService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._reminders = ReminderRepository(session)
        self._tasks = TaskRepository(session)

    async def schedule_for_tasks(self, user: User, tasks: list) -> int:
        offsets = user.preferences.get("default_reminders", ["-24h", "-2h"])
        count = 0
        for task in tasks:
            if task.ends_at is None:
                continue
            schedule = build_reminder_schedule(
                task,
                user_timezone=user.timezone,
                preference_offsets=offsets,
            )
            await self._reminders.schedule_for_task(user.id, task.id, schedule)
            count += len(schedule)
        return count

    async def mark_task_done(self, user_id: uuid.UUID, task_id: uuid.UUID) -> bool:
        result = await self._session.execute(
            select(Task).where(Task.id == task_id, Task.user_id == user_id)
        )
        task = result.scalar_one_or_none()
        if task is None:
            return False
        task.status = "done"
        await self._reminders.cancel_pending_for_task(task_id)
        await self._session.commit()
        if get_settings().enable_calendar_sync:
            await enqueue_calendar_sync(task.id, "delete")
        return True

    async def tasks_for_digest(self, user: User, days: int = 7) -> list[Task]:
        return await self._tasks.list_upcoming(user.id, days=days, limit=50)

    def current_week_start_ist(self) -> date:
        ist = ZoneInfo("Asia/Kolkata")
        today = datetime.now(ist).date()
        # Week starting Monday
        return today - timedelta(days=today.weekday())

    def next_week_range_ist(self) -> tuple[datetime, datetime]:
        ist = ZoneInfo("Asia/Kolkata")
        now = datetime.now(ist)
        week_start = now.date() - timedelta(days=now.weekday())
        start = datetime.combine(week_start, datetime.min.time(), tzinfo=ist)
        end = start + timedelta(days=7)
        return start.astimezone(timezone.utc), end.astimezone(timezone.utc)

    async def build_digest_message(self, user: User) -> str:
        tasks = await self.tasks_for_digest(user, days=7)
        mode = digest_mode_from_preferences(user.preferences)
        if mode == "smart":
            profile = get_tailor(user)
            return format_smart_weekly_digest(
                tasks,
                user.timezone,
                tailor_context=profile.context,
            )
        return format_weekly_digest(tasks, user.timezone)
