from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import header
from secondbrain.bot.queue import enqueue_calendar_sync
from secondbrain.config import get_settings
from secondbrain.db.repositories.calendar_mapping import CalendarMappingRepository
from secondbrain.db.repositories.task import TaskRepository
from secondbrain.db.repositories.user import UserRepository
from secondbrain.integrations.google_oauth import SCOPE_CALENDAR, build_auth_url

router = Router(name="calendar")


@router.message(Command("calendar_status"))
async def calendar_status(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return
    conf = (user.preferences or {}).get("google_calendar", {})
    sync_on = get_settings().enable_calendar_sync
    if conf.get("enabled") and conf.get("refresh_token"):
        cal_id = conf.get("calendar_id", "primary")
        sync_label = "on" if sync_on else "off (set ENABLE_CALENDAR_SYNC=true)"
        extra = (
            "\nBackfill saved events: <code>/calendar_sync</code>"
            if sync_on
            else ""
        )
        await message.answer(
            f"{header('Google Calendar')}\n"
            f"Connected · calendar <code>{cal_id}</code>\n"
            f"Auto-sync on save: <b>{sync_label}</b>{extra}"
        )
    else:
        await message.answer(
            f"{header('Google Calendar')}\n"
            "Not connected. Use <code>/connect calendar</code>"
        )


@router.message(Command("calendar_connect"))
async def calendar_connect(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    settings = get_settings()
    args = (message.text or "").replace("/calendar_connect", "", 1).strip().split()
    if not args and settings.google_client_id:
        state = f"{message.from_user.id}:calendar"
        url = build_auth_url(state=state, scopes=SCOPE_CALENDAR)
        await message.answer(
            f"{header('Connect Google Calendar')}\n"
            f"<a href=\"{url}\">Open Google sign-in</a>\n\n"
            "Or paste tokens manually:\n"
            "<code>/calendar_connect refresh:YOUR_TOKEN</code>"
        )
        return
    if not args:
        await message.answer(
            "Usage:\n"
            "<code>/connect calendar</code> — browser OAuth (recommended)\n"
            "<code>/calendar_connect refresh:TOKEN</code> — manual refresh token"
        )
        return
    token_arg = args[0].strip()
    calendar_id = args[1].strip() if len(args) > 1 else "primary"
    payload = {"enabled": True, "calendar_id": calendar_id}
    if token_arg.startswith("refresh:"):
        payload["refresh_token"] = token_arg.replace("refresh:", "", 1)
        payload["access_token"] = ""
    else:
        payload["access_token"] = token_arg
    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )
    await repo.update_preferences(user, {"google_calendar": payload})
    await message.answer(
        f"{header('Calendar connected')}\n"
        "Saved events sync when <code>ENABLE_CALENDAR_SYNC=true</code>."
    )


@router.message(Command("calendar_disconnect"))
async def calendar_disconnect(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return
    await repo.update_preferences(user, {"google_calendar": {"enabled": False}})
    await message.answer("Google Calendar disconnected.")


@router.message(Command("calendar_sync"))
async def calendar_sync(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    settings = get_settings()
    if not settings.enable_calendar_sync:
        await message.answer(
            f"{header('Google Calendar')}\n"
            "Sync is off. Set <code>ENABLE_CALENDAR_SYNC=true</code> in "
            "<code>.env</code> and restart the bot and worker."
        )
        return

    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return

    conf = (user.preferences or {}).get("google_calendar", {})
    if not (conf.get("enabled") and conf.get("refresh_token")):
        await message.answer(
            f"{header('Google Calendar')}\n"
            "Not connected. Use <code>/connect calendar</code> first."
        )
        return

    task_repo = TaskRepository(session)
    mapping_repo = CalendarMappingRepository(session)
    tasks = await task_repo.list_upcoming(user.id, days=90, limit=100)
    queued = 0
    for task in tasks:
        if await mapping_repo.get_for_task(task.id) is not None:
            continue
        if await enqueue_calendar_sync(task.id, "upsert"):
            queued += 1

    if queued == 0:
        await message.answer(
            f"{header('Google Calendar')}\n"
            "All upcoming saved events are already synced (or none to sync)."
        )
    else:
        await message.answer(
            f"{header('Google Calendar')}\n"
            f"Queued <b>{queued}</b> event{'s' if queued != 1 else ''} for sync. "
            "Check Google Calendar in a few seconds."
        )
