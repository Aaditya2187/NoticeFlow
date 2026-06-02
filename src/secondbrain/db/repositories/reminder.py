import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from secondbrain.db.models.digest_send import DigestSend
from secondbrain.db.models.reminder import Reminder
from secondbrain.db.models.task import Task
from secondbrain.db.models.user import User


class ReminderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_pending(
        self,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
        fire_at: datetime,
        template: str,
    ) -> Reminder:
        reminder = Reminder(
            user_id=user_id,
            task_id=task_id,
            fire_at=fire_at,
            template=template,
            channel="telegram",
            status="pending",
        )
        self._session.add(reminder)
        await self._session.flush()
        return reminder

    async def schedule_for_task(
        self,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
        schedule: list[tuple[str, datetime]],
    ) -> list[Reminder]:
        reminders: list[Reminder] = []
        for template, fire_at in schedule:
            reminders.append(
                await self.create_pending(user_id, task_id, fire_at, template)
            )
        return reminders

    async def claim_due(self, *, limit: int = 50, now: datetime | None = None) -> list[Reminder]:
        now = now or datetime.now(timezone.utc)
        result = await self._session.execute(
            select(Reminder)
            .where(Reminder.status == "pending", Reminder.fire_at <= now)
            .order_by(Reminder.fire_at.asc())
            .limit(limit)
            .options(selectinload(Reminder.user), selectinload(Reminder.task))
            .with_for_update(skip_locked=True)
        )
        return list(result.scalars().all())

    async def mark_sent(self, reminder: Reminder) -> None:
        reminder.status = "sent"
        reminder.last_attempt_at = datetime.now(timezone.utc)

    async def mark_failed(self, reminder: Reminder) -> None:
        reminder.attempt_count += 1
        reminder.last_attempt_at = datetime.now(timezone.utc)
        if reminder.attempt_count >= 3:
            reminder.status = "failed"
        else:
            reminder.status = "pending"
            reminder.fire_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    async def cancel_pending_for_task(self, task_id: uuid.UUID) -> None:
        await self._session.execute(
            update(Reminder)
            .where(Reminder.task_id == task_id, Reminder.status == "pending")
            .values(status="cancelled")
        )

    async def get_by_short_id(self, short_id: str, user_id: uuid.UUID) -> Reminder | None:
        if len(short_id) != 12:
            return None
        result = await self._session.execute(
            select(Reminder)
            .where(Reminder.user_id == user_id, Reminder.status.in_(("pending", "sending", "sent")))
            .options(selectinload(Reminder.task))
        )
        for reminder in result.scalars().all():
            if reminder.id.hex[:12] == short_id:
                return reminder
        return None

    async def snooze(self, reminder: Reminder, delta: timedelta) -> None:
        reminder.fire_at = datetime.now(timezone.utc) + delta
        reminder.status = "pending"
        reminder.template = "snooze"

    async def digest_already_sent(self, user_id: uuid.UUID, week_start: date) -> bool:
        result = await self._session.execute(
            select(DigestSend).where(
                DigestSend.user_id == user_id,
                DigestSend.week_start_date == week_start,
            )
        )
        return result.scalar_one_or_none() is not None

    async def record_digest_send(self, user_id: uuid.UUID, week_start: date) -> None:
        self._session.add(DigestSend(user_id=user_id, week_start_date=week_start))

    async def users_for_digest(self) -> list[User]:
        result = await self._session.execute(select(User))
        users = list(result.scalars().all())
        return [u for u in users if u.preferences.get("digest_enabled", True)]
