import uuid

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from secondbrain.bot.formatters import actionable_indices
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def _short_id(ingestion_id: uuid.UUID) -> str:
    return ingestion_id.hex[:12]


def build_confirmation_keyboard(
    ingestion_id: uuid.UUID,
    result: ExtractionResultV1,
    *,
    visible_indices: list[int] | None = None,
    selected_for_save: set[int] | None = None,
    show_all: bool = True,
    profile_filter_available: bool = False,
    group_choices: list[str] | None = None,
    selected_group: str | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    sid = _short_id(ingestion_id)
    visible = visible_indices if visible_indices is not None else actionable_indices(result)
    selected = selected_for_save if selected_for_save is not None else set(visible)
    save_count = len(selected & set(visible))

    for item_idx in visible:
        item = result.items[item_idx]
        on = item_idx in selected
        short_title = item.title[:22] + ("…" if len(item.title) > 22 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{'✅' if on else '◻️'} {short_title}",
                    callback_data=f"cfm:sel:{sid}:{item_idx}",
                ),
                InlineKeyboardButton(
                    text="📅 Date",
                    callback_data=f"cfm:edt:{sid}:{item_idx}",
                ),
            ]
        )
        if item.ends_at_resolution and item.ends_at_resolution.is_ambiguous:
            date_row = _date_buttons(sid, item_idx, item)
            if date_row:
                rows.append(date_row)

    rows.append(
        [
            InlineKeyboardButton(text="Select all", callback_data=f"cfm:all:{sid}"),
            InlineKeyboardButton(text="Clear all", callback_data=f"cfm:none:{sid}"),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=f"Save selected ({save_count})",
                callback_data=f"cfm:save:{sid}",
            ),
            InlineKeyboardButton(text="Discard", callback_data=f"cfm:discard:{sid}"),
        ]
    )
    if profile_filter_available:
        filter_label = "Show all events" if not show_all else "For me"
        rows.append(
            [
                InlineKeyboardButton(
                    text=filter_label,
                    callback_data=f"cfm:view:{sid}:{'all' if not show_all else 'me'}",
                )
            ]
        )
    if group_choices:
        group_buttons: list[InlineKeyboardButton] = []
        for group in group_choices[:4]:
            picked = selected_group and group.lower() == selected_group.lower()
            label = f"👥 {group}" + (" ✓" if picked else "")
            group_buttons.append(
                InlineKeyboardButton(text=label, callback_data=f"cfm:grp:{sid}:{group}")
            )
        rows.append(group_buttons)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _date_buttons(
    short_id: str,
    item_idx: int,
    item: ExtractionItemV1,
) -> list[InlineKeyboardButton]:
    buttons: list[InlineKeyboardButton] = []
    resolution = item.ends_at_resolution
    if not resolution:
        return buttons

    options: list[tuple[str, str]] = [(resolution.recommended, resolution.recommended_label)]
    for alt in resolution.alternatives[:3]:
        options.append((alt.value, alt.label))

    seen: set[str] = set()
    opt_idx = 0
    for value, label in options:
        if value in seen:
            continue
        seen.add(value)
        short = label[:28] + ("…" if len(label) > 28 else "")
        buttons.append(
            InlineKeyboardButton(
                text=short,
                callback_data=f"cfm:dt:{short_id}:{item_idx}:{opt_idx}",
            )
        )
        opt_idx += 1
    return buttons[:4]


def reminder_action_keyboard(reminder_id: uuid.UUID) -> InlineKeyboardMarkup:
    sid = reminder_id.hex[:12]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Done", callback_data=f"rem:done:{sid}"),
                InlineKeyboardButton(text="⏰ Snooze 1h", callback_data=f"rem:snooze:{sid}:1h"),
            ],
            [
                InlineKeyboardButton(
                    text="⏰ Tomorrow 9am",
                    callback_data=f"rem:snooze:{sid}:tomorrow",
                ),
            ],
        ]
    )
