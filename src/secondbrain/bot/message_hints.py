"""Parse one-off instructions for a single notice (not saved to tailor profile)."""

from __future__ import annotations

import re

HINT_LINE_PREFIXES = (">>>", "hint:")


def split_text_and_hint(text: str) -> tuple[str, str | None]:
    """First line starting with >>> or hint: is removed from body and stored as hint."""
    stripped = text.strip()
    if not stripped:
        return "", None

    lines = stripped.splitlines()
    first = lines[0].strip()
    hint: str | None = None
    for prefix in HINT_LINE_PREFIXES:
        if first.lower().startswith(prefix):
            hint = first[len(prefix) :].strip()
            body_lines = lines[1:]
            body = "\n".join(body_lines).strip()
            return body, hint or None

    return stripped, None


def split_caption_and_hint(caption: str | None) -> tuple[str | None, str | None]:
    if not caption:
        return None, None
    stripped = caption.strip()
    for prefix in HINT_LINE_PREFIXES:
        if stripped.lower().startswith(prefix):
            hint = stripped[len(prefix) :].strip()
            return None, hint or None
    return stripped, None


def hint_to_ui_patch(hint: str | None) -> dict:
    """Best-effort parse of group from a one-notice hint (for confirmation UI)."""
    if not hint:
        return {}
    ui: dict = {"message_hint": hint}
    lowered = hint.lower()

    group_match = re.search(
        r"(?:group|grp|section)\s*[:#]?\s*([A-Za-z0-9]+)",
        hint,
        re.IGNORECASE,
    )
    if group_match:
        ui["group"] = group_match.group(1).strip()
    elif re.fullmatch(r"g?\s*\d+", lowered.replace(" ", "")):
        ui["group"] = hint.strip()

    return ui


def initial_ui_state(
    *,
    message_hint: str | None = None,
    tailor_configured: bool = False,
) -> dict:
    ui = hint_to_ui_patch(message_hint)
    if tailor_configured and not ui.get("group"):
        ui.setdefault("show_all", False)
    else:
        ui.setdefault("show_all", True)
    return ui


def attach_ui_to_payload(payload: dict, ui: dict) -> dict:
    merged = dict(payload)
    merged["_ui"] = ui
    return merged


