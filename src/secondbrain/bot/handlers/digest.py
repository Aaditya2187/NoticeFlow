from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import divider, header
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
            "Mode: <b>classic</b> (original list format)\n\n"
            "Try smart sections: <code>/digest smart</code>"
        )
        return

    if args in ("smart", "on", "v2"):
        prefs["digest_mode"] = "smart"
        user.preferences = prefs
        await message.answer(
            f"{header('Weekly digest')}\n"
            f"{divider()}\n"
            "Mode: <b>smart</b> — due in 24h, conflicts, /tailor highlights\n\n"
            "Revert anytime: <code>/digest classic</code>"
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
        f"Status: <b>{'on' if enabled else 'off'}</b>\n"
        f"Mode: <b>{mode}</b>\n"
        "Sends automatically <b>Sunday 9:00 AM IST</b>.\n\n"
        "<code>/digest classic</code> — simple list (default)\n"
        "<code>/digest smart</code> — 24h + conflicts + tailor\n"
        "<code>/digest preview</code> — send now\n"
        "<code>/digest disable</code> · <code>/digest enable</code>"
    )
