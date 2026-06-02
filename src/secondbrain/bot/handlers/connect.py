from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import header
from secondbrain.config import get_settings
from secondbrain.db.repositories.user import UserRepository
from secondbrain.integrations.google_oauth import SCOPE_CALENDAR, SCOPE_GMAIL, build_auth_url

router = Router(name="connect")


def _oauth_ready() -> bool:
    settings = get_settings()
    return bool(settings.google_client_id and settings.google_client_secret)


@router.message(Command("connect"))
async def cmd_connect(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    if not _oauth_ready():
        await message.answer(
            f"{header('Google connect')}\n"
            "Set <code>GOOGLE_CLIENT_ID</code>, <code>GOOGLE_CLIENT_SECRET</code>, "
            "and <code>GOOGLE_REDIRECT_URI</code> in your environment.\n\n"
            "Manual fallback: <code>/calendar_connect refresh:…</code>"
        )
        return

    args = (message.text or "").replace("/connect", "", 1).strip().lower()
    if args not in ("gmail", "calendar", ""):
        await message.answer("Usage: <code>/connect gmail</code> or <code>/connect calendar</code>")
        return
    service = args or "gmail"

    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )

    scopes = SCOPE_GMAIL if service == "gmail" else SCOPE_CALENDAR
    state = f"{message.from_user.id}:{service}"
    url = build_auth_url(state=state, scopes=scopes)

    label = "Gmail" if service == "gmail" else "Google Calendar"
    await message.answer(
        f"{header(f'Connect {label}')}\n"
        f"Open this link in your browser, sign in, and approve access:\n\n"
        f"<a href=\"{url}\">Connect {label}</a>\n\n"
        f"Then check status: <code>/{service}_status</code>"
    )


@router.message(Command("gmail_status"))
async def gmail_status(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    user = await UserRepository(session).get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return
    conf = (user.preferences or {}).get("gmail", {})
    if conf.get("enabled") and conf.get("refresh_token"):
        await message.answer(
            f"{header('Gmail')}\n"
            "Status: <b>connected</b>\n"
            "New academic emails are checked every 5 minutes.\n"
            "Disconnect: <code>/gmail_disconnect</code>"
        )
    else:
        await message.answer(
            f"{header('Gmail')}\n"
            "Status: <b>not connected</b>\n"
            "Connect: <code>/connect gmail</code>"
        )


@router.message(Command("gmail_disconnect"))
async def gmail_disconnect(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return
    await repo.update_preferences(user, {"gmail": {"enabled": False}})
    await message.answer("Gmail disconnected.")
