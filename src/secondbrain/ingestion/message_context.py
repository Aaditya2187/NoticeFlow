"""Persist one-off message hints on ingestion rows."""

from __future__ import annotations

import json


def encode_ingestion_hint(message_hint: str | None) -> str | None:
    if not message_hint:
        return None
    return json.dumps({"message_hint": message_hint})


def load_message_hint(raw_text: str | None) -> str | None:
    if not raw_text:
        return None
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        return None
    if isinstance(data, dict):
        hint = data.get("message_hint")
        return str(hint).strip() if hint else None
    return None
