import secrets

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import divider, header
from secondbrain.config import get_settings
from secondbrain.db.repositories.user import UserRepository

router = Router(name="extension")


def _api_base() -> str:
    settings = get_settings()
    return settings.api_public_url.rstrip("/")


@router.message(Command("extension_token"))
async def cmd_extension_token(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )

    args = (message.text or "").replace("/extension_token", "", 1).strip().lower()
    prefs = dict(user.preferences or {})
    existing = (prefs.get("extension_token") or "").strip()

    if args in ("refresh", "new", "rotate"):
        token = secrets.token_urlsafe(32)
        prefs["extension_token"] = token
        user.preferences = prefs
        await message.answer(
            f"{header('Extension token')}\n"
            f"{divider()}\n"
            "New token generated (old one no longer works):\n\n"
            f"<code>{token}</code>\n\n"
            f"API base: <code>{_api_base()}</code>\n"
            "Install: see <code>extension/README.md</code> in the project folder."
        )
        return

    if not existing:
        token = secrets.token_urlsafe(32)
        prefs["extension_token"] = token
        user.preferences = prefs
        existing = token

    await message.answer(
        f"{header('Browser extension')}\n"
        f"{divider()}\n"
        "Load the extension from the project's <code>extension/</code> folder "
        "(Chrome → Extensions → Developer mode → Load unpacked).\n\n"
        "<b>Your token</b>\n"
        f"<code>{existing}</code>\n\n"
        f"<b>API</b>  <code>{_api_base()}/api/v1/ingest</code>\n\n"
        "Rotate: <code>/extension_token refresh</code>"
    )
