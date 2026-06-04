from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import cmd_row, divider, header, muted
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.reminder_service import ReminderService
from secondbrain.reminders.smart_digest import digest_mode_from_preferences

router = Router(name="digest")


@router.message(Command("digest"))
async def cmd_digest(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return

    args = (message.text or "").replace("/digest", "", 1).strip().lower()
    prefs = dict(user.preferences or {})
    mode = digest_mode_from_preferences(prefs)

    if args in ("classic", "simple", "off"):
        prefs["digest_mode"] = "classic"
        user.preferences = prefs
        await message.answer(
            f"{header('Weekly digest')}\n"
            f"{divider()}\n"
            "Mode  <b>Classic</b>\n\n"
            f"{cmd_row('/digest smart', 'Detailed sections and conflicts')}"
        )
        return

    if args in ("smart", "on", "v2"):
        prefs["digest_mode"] = "smart"
        user.preferences = prefs
        await message.answer(
            f"{header('Weekly digest')}\n"
            f"{divider()}\n"
            "Mode  <b>Smart</b>\n"
            f"{muted('Due in 24h, conflicts, registration deadlines, tailor highlights')}\n\n"
            f"{cmd_row('/digest classic', 'Switch to simple list')}"
        )
        return

    if args == "preview":
        service = ReminderService(session)
        preview = await service.build_digest_message(user)
        await message.answer(preview)
        return

    if args == "disable":
        prefs["digest_enabled"] = False
        user.preferences = prefs
        await message.answer("Weekly digest disabled. Enable: <code>/digest enable</code>")
        return

    if args == "enable":
        prefs["digest_enabled"] = True
        user.preferences = prefs
        await message.answer(f"Weekly digest enabled ({mode} mode).")
        return

    enabled = prefs.get("digest_enabled", True)
    await message.answer(
        f"{header('Weekly digest')}\n"
        f"{divider()}\n"
        f"Status  <b>{'On' if enabled else 'Off'}</b>\n"
        f"Mode  <b>{mode.title()}</b>\n"
        f"{muted('Sends Sunday 9:00 AM IST')}\n\n"
        f"{cmd_row('/digest classic', 'Simple list (default)')}\n"
        f"{cmd_row('/digest smart', '24h, conflicts, tailor highlights')}\n"
        f"{cmd_row('/digest preview', 'Send digest now')}\n"
        f"{cmd_row('/digest disable', 'Turn off')}  ·  "
        f"<code>/digest enable</code>"
    )
