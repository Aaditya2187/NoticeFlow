"""One-time /tailor profile — free-text background for every extraction."""

from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.copy import (
    FULL_HELP,
    TAILOR_HELP,
    TAILOR_SAMPLE_OUTLINE,
    divider,
    header,
    tailor_profile_block,
)
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.user_profile import TailorProfile, get_tailor, save_tailor

router = Router(name="tailor")


async def _save_context(
    message: Message,
    user,
    profile: TailorProfile,
    *,
    replaced: bool,
    was_empty: bool,
) -> None:
    user.preferences = save_tailor(user, profile)
    if was_empty:
        await message.answer(
            f"{header('Profile saved')}\n"
            f"{divider()}\n"
            "We will use this on every notice you send.\n\n"
            "Send a notice anytime, or <code>/help</code> for the full guide."
        )
        return
    note = "<i>Replaced</i> your previous text." if replaced else "<i>Added</i> to your profile."
    await message.answer(
        f"{header('Profile updated')}\n{divider()}\n{note}\n\nView: <code>/tailor edit</code>"
    )


@router.message(Command("tailor"))
async def cmd_tailor(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    repo = UserRepository(session)
    user = await repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        user = await repo.upsert_from_telegram(
            telegram_id=message.from_user.id,
            display_name=message.from_user.full_name,
        )

    text = message.text or ""
    args = text.replace("/tailor", "", 1).strip()
    profile = get_tailor(user)

    if not args:
        if not profile.is_configured():
            await message.answer(TAILOR_SAMPLE_OUTLINE)
        else:
            await message.answer(tailor_profile_block(profile))
        return

    lower = args.lower()

    if lower == "clear":
        user.preferences = save_tailor(user, TailorProfile())
        await message.answer(
            f"{header('Profile cleared')}\n{divider()}\n"
            "Set up again with <code>/tailor sample</code>."
        )
        return

    if lower in ("sample", "outline", "example"):
        await message.answer(TAILOR_SAMPLE_OUTLINE)
        return

    if lower == "edit" or lower == "show":
        if lower == "edit":
            if profile.context:
                body = (
                    f"{header('Your profile')}\n"
                    f"{divider()}\n"
                    f"<blockquote>{escape(profile.context[:4000])}</blockquote>\n\n"
                    "<b>Change it</b>\n"
                    "• <code>/tailor set …</code> — replace entirely\n"
                    "• <code>/tailor append …</code> — add without erasing"
                )
            else:
                body = TAILOR_SAMPLE_OUTLINE
            await message.answer(body)
            return
        await message.answer(tailor_profile_block(profile))
        return

    if lower == "help":
        await message.answer(TAILOR_HELP)
        return

    if lower == "commands":
        await message.answer(FULL_HELP)
        return

    if lower.startswith("set "):
        was_empty = not profile.is_configured()
        profile.context = args[4:].strip()
        await _save_context(message, user, profile, replaced=True, was_empty=was_empty)
        return

    if lower.startswith("append "):
        was_empty = not profile.is_configured()
        addition = args[7:].strip()
        if profile.context:
            profile.context = f"{profile.context.rstrip()}\n\n{addition}"
        else:
            profile.context = addition
        await _save_context(message, user, profile, replaced=False, was_empty=was_empty)
        return

    # Deprecated structured subcommands → point users to free text
    if lower.startswith(("group ", "roll ", "interests ", "subject ")):
        await message.answer(
            f"{header('Use one paragraph')}\n"
            "Put groups, roll number, and interests inside your profile text instead.\n\n"
            "<code>/tailor sample</code> — outline\n"
            "<code>/tailor set …</code> — save"
        )
        return

    if args and not args.startswith("/"):
        was_empty = not profile.is_configured()
        profile.context = args.strip()
        await _save_context(message, user, profile, replaced=True, was_empty=was_empty)
        return

    await message.answer(TAILOR_HELP)
