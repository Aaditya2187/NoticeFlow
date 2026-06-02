from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.bot.upcoming_view import (
    CATEGORY_FILTERS,
    VIEW_BY_TYPE,
    VIEW_TIMELINE,
    category_counts,
    format_upcoming_message,
    parse_upcoming_callback,
)
from secondbrain.db.repositories.user import UserRepository
from secondbrain.domain.task_service import TaskService

router = Router(name="upcoming")

RANGE_LABELS = {
    "2w": "2 weeks",
    "1m": "1 month",
    "all": "all time",
}

DEFAULT_RANGE = "2w"
DEFAULT_CAT = "all"
DEFAULT_VIEW = VIEW_TIMELINE


def _mark(label: str, active: bool) -> str:
    return f"• {label}" if active else label


def _range_days(range_key: str) -> int | None:
    if range_key == "2w":
        return 14
    if range_key == "1m":
        return 30
    return None


def _build_keyboard(
    range_key: str,
    cat_key: str,
    view_key: str,
    counts: dict[str, int],
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=_mark("2 weeks", range_key == "2w"),
                callback_data=f"upc:2w:{cat_key}:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("1 month", range_key == "1m"),
                callback_data=f"upc:1m:{cat_key}:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("All", range_key == "all"),
                callback_data=f"upc:all:{cat_key}:{view_key}",
            ),
        ],
        [
            InlineKeyboardButton(
                text=_mark("All types", cat_key == "all"),
                callback_data=f"upc:{range_key}:all:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Quizzes", cat_key == "quiz"),
                callback_data=f"upc:{range_key}:quiz:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Assignments", cat_key == "asg"),
                callback_data=f"upc:{range_key}:asg:{view_key}",
            ),
        ],
        [
            InlineKeyboardButton(
                text=_mark("Exams", cat_key == "exam"),
                callback_data=f"upc:{range_key}:exam:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Comps", cat_key == "hack"),
                callback_data=f"upc:{range_key}:hack:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Workshops", cat_key == "wks"),
                callback_data=f"upc:{range_key}:wks:{view_key}",
            ),
        ],
        [
            InlineKeyboardButton(
                text=_mark("Clubs", cat_key == "club"),
                callback_data=f"upc:{range_key}:club:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Forms", cat_key == "form"),
                callback_data=f"upc:{range_key}:form:{view_key}",
            ),
            InlineKeyboardButton(
                text=_mark("Other", cat_key == "oth"),
                callback_data=f"upc:{range_key}:oth:{view_key}",
            ),
        ],
        [
            InlineKeyboardButton(
                text=_mark("Soonest first", view_key == VIEW_TIMELINE),
                callback_data=f"upc:{range_key}:{cat_key}:{VIEW_TIMELINE}",
            ),
            InlineKeyboardButton(
                text=_mark("By type", view_key == VIEW_BY_TYPE),
                callback_data=f"upc:{range_key}:{cat_key}:{VIEW_BY_TYPE}",
            ),
        ],
    ]

    # Hint row: show non-zero category totals when viewing all
    if cat_key == "all" and counts:
        hints: list[str] = []
        mapping = {
            "quiz": "quiz",
            "assignment": "asg",
            "exam": "exam",
            "hackathon": "hack",
            "workshop": "wks",
        }
        for db_cat, short in mapping.items():
            n = counts.get(db_cat, 0)
            if n:
                hints.append(f"{CATEGORY_FILTERS[short][0][:4]}:{n}")
        if hints:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"Counts · {' · '.join(hints[:5])}",
                        callback_data=f"upc:{range_key}:all:{view_key}",
                    )
                ]
            )

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _render(
    user_id,
    session: AsyncSession,
    range_key: str,
    cat_key: str,
    view_key: str,
) -> tuple[str, InlineKeyboardMarkup]:
    days = _range_days(range_key)
    tasks = await TaskService(session).list_upcoming(user_id, days=days)
    counts = category_counts(tasks)
    body = format_upcoming_message(
        tasks,
        range_label=RANGE_LABELS[range_key],
        cat_key=cat_key,
        view_key=view_key,
    )
    keyboard = _build_keyboard(range_key, cat_key, view_key, counts)
    return body, keyboard


@router.message(Command("upcoming"))
async def cmd_upcoming(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(message.from_user.id)
    if user is None:
        await message.answer("Send /start first.")
        return

    body, keyboard = await _render(user.id, session, DEFAULT_RANGE, DEFAULT_CAT, DEFAULT_VIEW)
    await message.answer(body, reply_markup=keyboard)


@router.callback_query(F.data.startswith("upc:"))
async def upcoming_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    if not callback.data or not callback.from_user:
        return

    parsed = parse_upcoming_callback(callback.data)
    if parsed is None:
        await callback.answer("Unknown action")
        return

    range_key, cat_key, view_key = parsed
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if user is None:
        await callback.answer("Send /start first")
        return

    body, keyboard = await _render(user.id, session, range_key, cat_key, view_key)
    await callback.answer(CATEGORY_FILTERS[cat_key][0])
    if callback.message:
        await callback.message.edit_text(body, reply_markup=keyboard)
