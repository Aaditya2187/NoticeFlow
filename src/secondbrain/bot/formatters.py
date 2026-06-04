import re
from html import escape

from secondbrain.bot.copy import (
    MSG_NO_EVENTS,
    confirmation_intro,
    detail_line,
    divider,
    gmail_confirmation_intro,
    muted,
)
from secondbrain.extraction.casual import format_human_ist
from secondbrain.extraction.display import actionable_indices
from secondbrain.extraction.normalize import parse_iso_datetime
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1

__all__ = ["actionable_indices", "format_confirmation_message", "format_item_block", "item_context_blurb"]

_DATE_LIKE = re.compile(
    r"^\s*(due|on|by|at|before|after|register|registration|submit)?\s*"
    r"[\d./\-]+|^\s*\d{1,2}(st|nd|rd|th)?\s+\w+",
    re.IGNORECASE,
)


def _format_date_line(item: ExtractionItemV1) -> str:
    resolution = item.ends_at_resolution
    if resolution and resolution.recommended_label:
        line = escape(resolution.recommended_label)
        if resolution.is_ambiguous:
            line += f"  {muted('ambiguous date')}"
        return line
    if item.ends_at:
        parsed = parse_iso_datetime(item.ends_at, item.timezone)
        if parsed:
            return escape(format_human_ist(parsed, item.timezone))
        return escape(item.ends_at)
    return muted("Date not confirmed")


def _role_badge(item: ExtractionItemV1) -> str:
    if item.item_role == "registration":
        return f"{muted('Register')} · "
    if item.item_role == "submission":
        return f"{muted('Submit')} · "
    return ""


def _truncate(text: str, max_len: int) -> str:
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def _quote_as_context(quote: str) -> str | None:
    cleaned = quote.strip()
    if len(cleaned) < 12:
        return None
    if _DATE_LIKE.match(cleaned) and len(cleaned) < 40:
        return None
    return cleaned


def item_context_blurb(item: ExtractionItemV1, *, prefer_summary: bool = True) -> str | None:
    if prefer_summary and item.summary and item.summary.strip():
        return _truncate(item.summary.strip(), 220)

    for quote in item.evidence_quotes:
        context = _quote_as_context(quote)
        if context:
            return _truncate(context, 220)

    if item.action_required and item.action_required.strip():
        action = item.action_required.strip()
        if len(action) > 20:
            return _truncate(action, 220)
    return None


def _format_registration_link(url: str) -> str:
    safe_url = escape(url.strip(), quote=True)
    return detail_line("Link", f'<a href="{safe_url}">Register or apply</a>')


def format_item_block(
    item: ExtractionItemV1,
    index: int,
    total: int,
    *,
    selected: bool = True,
    show_context: bool = False,
) -> str:
    mark = "▸" if selected else "○"
    num = f"{index}/{total} · " if total > 1 else ""
    lines = [
        f"{mark} {num}{_role_badge(item)}<b>{escape(item.title)}</b>",
        detail_line("When", _format_date_line(item)),
    ]

    if show_context:
        blurb = item_context_blurb(item)
        if blurb:
            lines.append(detail_line("About", escape(blurb)))

    if item.venue:
        lines.append(detail_line("Where", escape(item.venue)))

    if item.registration_url:
        lines.append(_format_registration_link(item.registration_url))

    if (
        show_context
        and item.action_required
        and item.action_required.strip()
        and item_context_blurb(item) != item.action_required.strip()
    ):
        lines.append(
            detail_line("Action", escape(_truncate(item.action_required.strip(), 120)))
        )

    return "\n".join(lines)


def is_gmail_review(*, ingestion_channel: str | None, result: ExtractionResultV1) -> bool:
    if ingestion_channel == "gmail":
        return True
    return result.source_type == "gmail"


def format_confirmation_message(
    result: ExtractionResultV1,
    overall_confidence: float,
    *,
    item_indices: list[int] | None = None,
    selected_indices: set[int] | None = None,
    hidden_count: int = 0,
    filter_reason: str | None = None,
    ingestion_channel: str | None = None,
    email_subject: str | None = None,
) -> str:
    del overall_confidence  # not shown to user

    if not result.items:
        return MSG_NO_EVENTS

    indices = item_indices if item_indices is not None else actionable_indices(result)
    if selected_indices is None:
        selected_indices = set(indices)

    gmail = is_gmail_review(ingestion_channel=ingestion_channel, result=result)
    selected_n = len(selected_indices & set(indices))
    if gmail:
        intro = gmail_confirmation_intro(
            len(indices),
            selected_n,
            email_subject=email_subject,
            email_summary=result.raw_summary or None,
        )
    else:
        intro = confirmation_intro(len(indices), selected_n)

    parts = [intro, ""]
    if hidden_count > 0:
        hint = filter_reason or "Use the buttons below to adjust the list"
        parts.append(f"{muted(f'{hidden_count} more hidden · {escape(hint)}')}\n")

    for display_idx, item_idx in enumerate(indices, start=1):
        item = result.items[item_idx]
        parts.append(
            format_item_block(
                item,
                display_idx,
                len(indices),
                selected=item_idx in selected_indices,
                show_context=gmail or bool(item.summary),
            )
        )
        parts.append("")

    parts.append(divider())
    return "\n".join(parts).strip()
