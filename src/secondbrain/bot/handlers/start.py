from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import build_welcome_message, cmd_row, divider, header
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.user_profile import get_tailor

router = Router(name="start")

TIMEZONE_KEYBOARD_TEXT = "Timezone set to IST (Asia/Kolkata)."


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    repo = UserRepository(session)
    user = await repo.upsert_from_telegram(
        telegram_id=message.from_user.id,
        display_name=message.from_user.full_name,
        timezone="Asia/Kolkata",
    )

    profile = get_tailor(user)
    await message.answer(build_welcome_message(profile_configured=profile.is_configured()))


@router.callback_query(F.data == "tz:Asia/Kolkata")
async def set_timezone_ist(callback: CallbackQuery, session: AsyncSession) -> None:
    if not callback.from_user:
        return

    repo = UserRepository(session)
    await repo.upsert_from_telegram(
        telegram_id=callback.from_user.id,
        display_name=callback.from_user.full_name,
        timezone="Asia/Kolkata",
    )
    await callback.answer(TIMEZONE_KEYBOARD_TEXT)
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)


@router.message(Command("group"))
async def cmd_group_legacy(message: Message) -> None:
    await message.answer(
        f"{header('Profile')}\n"
        f"{divider()}\n"
        "Include your groups in your profile paragraph:\n"
        f"{cmd_row('/tailor set COL100 G2, ELL101 G1 …', 'Saved for every notice')}\n\n"
        "This message only:\n"
        f"{cmd_row('>>> group G3', 'At the top of a notice')}\n\n"
        "Outline: <code>/tailor sample</code>"
    )


@router.message(Command("interests"))
async def cmd_interests_legacy(message: Message) -> None:
    await message.answer(
        f"{header('Profile')}\n"
        f"{divider()}\n"
        "Mention what you care about in your profile:\n"
        f"{cmd_row('/tailor set … talks, hackathons …', 'Saved for every notice')}\n\n"
        "Guide: <code>/help</code>"
    )
