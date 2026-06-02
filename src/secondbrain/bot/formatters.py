from html import escape

from secondbrain.bot.copy import MSG_NO_EVENTS, confirmation_intro, divider
from secondbrain.extraction.casual import format_human_ist
from secondbrain.extraction.normalize import parse_iso_datetime
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def _has_time(item: ExtractionItemV1) -> bool:
    if item.ends_at or item.starts_at:
        return True
    if item.ends_at_resolution and item.ends_at_resolution.recommended:
        return True
    return False


def actionable_indices(result: ExtractionResultV1) -> list[int]:
    indices = [
        i
        for i, item in enumerate(result.items)
        if item.kind != "info_only" and _has_time(item)
    ]
    return indices if indices else list(range(len(result.items)))


def _format_date_line(item: ExtractionItemV1) -> str:
    resolution = item.ends_at_resolution
    if resolution and resolution.recommended_label:
        line = escape(resolution.recommended_label)
        if resolution.is_ambiguous:
            line += " · ambiguous date"
        return line
    if item.ends_at:
        parsed = parse_iso_datetime(item.ends_at, item.timezone)
        if parsed:
            return escape(format_human_ist(parsed, item.timezone))
        return escape(item.ends_at)
    return "Date not confirmed"


def _role_badge(item: ExtractionItemV1) -> str:
    if item.item_role == "registration":
        return "📝 Register · "
    if item.item_role == "submission":
        return "📤 Submit · "
    return ""


def format_item_block(
    item: ExtractionItemV1,
    index: int,
    total: int,
    *,
    selected: bool = True,
) -> str:
    mark = "●" if selected else "○"
    num = f"{index}/{total} · " if total > 1 else ""
    lines = [
        f"{mark} {num}{_role_badge(item)}<b>{escape(item.title)}</b>",
        f"   { _format_date_line(item)}",
    ]
    if item.venue:
        lines.append(f"   📍 {escape(item.venue)}")
    elif item.registration_url:
        lines.append(f"   🔗 {escape(item.registration_url)}")
    return "\n".join(lines)


def format_confirmation_message(
    result: ExtractionResultV1,
    overall_confidence: float,
    *,
    item_indices: list[int] | None = None,
    selected_indices: set[int] | None = None,
    hidden_count: int = 0,
    filter_reason: str | None = None,
) -> str:
    del overall_confidence  # not shown to user

    if not result.items:
        return MSG_NO_EVENTS

    indices = item_indices if item_indices is not None else actionable_indices(result)
    if selected_indices is None:
        selected_indices = set(indices)

    parts = [confirmation_intro(len(indices), len(selected_indices & set(indices))), ""]
    if hidden_count > 0:
        hint = filter_reason or "Use the buttons below to adjust the list"
        parts.append(f"<i>{hidden_count} more hidden · {escape(hint)}</i>\n")

    for display_idx, item_idx in enumerate(indices, start=1):
        item = result.items[item_idx]
        parts.append(
            format_item_block(
                item,
                display_idx,
                len(indices),
                selected=item_idx in selected_indices,
            )
        )
        parts.append("")

    parts.append(divider())
    return "\n".join(parts).strip()
