from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import divider, header
from secondbrain.branding import APP_NAME, APP_TAGLINE
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.user_profile import get_tailor

router = Router(name="start")

TIMEZONE_KEYBOARD_TEXT = "Timezone set to IST (Asia/Kolkata)."


def build_start_message(*, profile_configured: bool) -> str:
    lines = [
        header(f"Welcome to {APP_NAME}"),
        divider(),
        APP_TAGLINE,
        "Send text, links, photos, or PDFs — review events, save what matters.",
        "Casual OK: <code>quiz on 12th june</code> · <code>Qu9z tmrw</code>",
        "",
        "<b>Commands</b>",
        "<code>/upcoming</code> — schedule (filter by quizzes, exams, comps…)",
        "<code>/tailor</code> — your profile · <code>/tailor sample</code> for outline",
        "<code>/digest</code> — weekly summary · <code>/digest smart</code> for detailed",
        "<code>/connect calendar</code> — Google Calendar sync",
        "<code>/connect gmail</code> — email notices (optional)",
        "<code>/help</code> — full list",
        "",
        "<i>Tip: paste a notice or forward a poster anytime — no command needed.</i>",
    ]
    if not profile_configured:
        lines.extend(
            [
                "",
                divider(),
                "<b>First time here?</b>",
                "1. <code>/tailor sample</code> — what to put in your profile",
                "2. <code>/tailor set …</code> — groups, roll, interests (one paragraph)",
                "3. Send any notice — we'll return a review card",
            ]
        )
    return "\n".join(lines)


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
    await message.answer(build_start_message(profile_configured=profile.is_configured()))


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
        "Include your groups in your profile paragraph:\n"
        "<code>/tailor set COL100 G2, ELL101 G1 …</code>\n\n"
        "This notice only: <code>&gt;&gt;&gt; group G3</code>\n"
        "Outline: <code>/tailor sample</code>"
    )


@router.message(Command("interests"))
async def cmd_interests_legacy(message: Message) -> None:
    await message.answer(
        f"{header('Profile')}\n"
        "Mention what you care about in your profile:\n"
        "<code>/tailor set … talks, hackathons …</code>\n\n"
        "Commands: <code>/help</code>"
    )
