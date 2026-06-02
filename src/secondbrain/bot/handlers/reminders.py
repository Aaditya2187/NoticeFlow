from datetime import timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.repositories.reminder import ReminderRepository
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.reminder_service import ReminderService

router = Router(name="reminders")


@router.callback_query(F.data.startswith("rem:"))
async def handle_reminder_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    if not callback.data or not callback.from_user:
        return

    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer("Invalid")
        return

    action = parts[1]
    short_id = parts[2]

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if user is None:
        await callback.answer("Send /start first")
        return

    reminder_repo = ReminderRepository(session)
    reminder = await reminder_repo.get_by_short_id(short_id, user.id)
    if reminder is None:
        await callback.answer("Reminder expired")
        return

    service = ReminderService(session)

    if action == "done":
        ok = await service.mark_task_done(user.id, reminder.task_id)
        if ok:
            await callback.answer("Marked done!")
            if callback.message:
                await callback.message.edit_text(
                    f"✅ Done — <b>{reminder.task.title if reminder.task else 'Task'}</b>"
                )
        else:
            await callback.answer("Task not found", show_alert=True)
        return

    if action == "snooze" and len(parts) >= 4:
        kind = parts[3]
        if kind == "1h":
            delta = timedelta(hours=1)
        elif kind == "tomorrow":
            from datetime import datetime
            from zoneinfo import ZoneInfo

            ist = ZoneInfo(user.timezone)
            now = datetime.now(ist)
            tomorrow_9 = now.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=1)
            if tomorrow_9 <= now:
                tomorrow_9 += timedelta(days=1)
            from datetime import timezone as tz

            delta = tomorrow_9.astimezone(tz.utc) - datetime.now(tz.utc)
        else:
            await callback.answer("Unknown snooze")
            return

        await reminder_repo.snooze(reminder, delta)
        await callback.answer("Snoozed")
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=None)
        return

    await callback.answer("Unknown action")


@router.message(Command("snooze"))
async def cmd_snooze_hint(message: Message) -> None:
    await message.answer("Reply to a reminder message and tap ⏰ Snooze, or use the buttons on the reminder.")
