from __future__ import annotations

import base64
import logging
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx

from secondbrain.integrations.google_oauth import refresh_access_token

logger = logging.getLogger(__name__)

GMAIL_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
from secondbrain.branding import GMAIL_PROCESSED_LABEL

PROCESSED_LABEL = GMAIL_PROCESSED_LABEL


def build_gmail_list_query(base_query: str, *, max_age_days: int) -> str:
    """Combine user query with recency filter so old academic mail is not ingested."""
    q = (base_query or "").strip()
    if max_age_days < 1:
        max_age_days = 1
    recency = f"newer_than:{max_age_days}d"
    if "newer_than:" in q.lower():
        return q
    if q:
        return f"({q}) {recency}"
    return recency


async def ensure_access_token(gmail_conf: dict) -> str:
    token = (gmail_conf.get("access_token") or "").strip()
    if token:
        return token
    refresh = (gmail_conf.get("refresh_token") or "").strip()
    if not refresh:
        raise RuntimeError("Gmail is connected without a refresh token")
    data = await refresh_access_token(refresh)
    token = data.get("access_token", "")
    if not token:
        raise RuntimeError("Gmail token refresh failed")
    gmail_conf["access_token"] = token
    return token


async def list_unprocessed_messages(
    gmail_conf: dict,
    *,
    query: str,
    max_results: int = 10,
    max_age_days: int = 4,
) -> list[dict]:
    token = await ensure_access_token(gmail_conf)
    scoped_query = build_gmail_list_query(query, max_age_days=max_age_days)
    params = {
        "q": f"({scoped_query}) -label:{PROCESSED_LABEL}",
        "maxResults": max_results,
    }
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(f"{GMAIL_BASE}/messages", headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        messages = data.get("messages") or []
        detailed: list[dict] = []
        for item in messages:
            msg_id = item.get("id")
            if not msg_id:
                continue
            detail = await client.get(
                f"{GMAIL_BASE}/messages/{msg_id}",
                headers=headers,
                params={"format": "full"},
            )
            detail.raise_for_status()
            full = detail.json()
            if not _message_within_max_age(full, max_age_days=max_age_days):
                logger.debug(
                    "Skipping Gmail message %s older than %s days",
                    msg_id,
                    max_age_days,
                )
                continue
            detailed.append(full)
        return detailed


def subject_from_ingestion_text(text: str | None) -> str | None:
    """Parse Subject: line from email bodies produced by message_to_plain_text."""
    if not text:
        return None
    for line in text.splitlines()[:3]:
        if line.lower().startswith("subject:"):
            subject = line.split(":", 1)[1].strip()
            return subject or None
    return None


def message_to_plain_text(message: dict) -> tuple[str, str, str]:
    """Return subject, plain body, message id."""
    headers = {
        h["name"].lower(): h["value"]
        for h in message.get("payload", {}).get("headers", [])
        if h.get("name") and h.get("value")
    }
    subject = headers.get("subject", "(no subject)")
    body = _extract_body(message.get("payload", {}))
    body = TAG_RE.sub(" ", body)
    body = WS_RE.sub(" ", body).strip()
    combined = f"Subject: {subject}\n\n{body}".strip()
    return subject, combined[:12000], message["id"]


def _extract_body(payload: dict) -> str:
    if not payload:
        return ""
    mime = payload.get("mimeType", "")
    data = payload.get("body", {}).get("data")
    if data and mime.startswith("text/"):
        return _decode_b64(data)
    parts = payload.get("parts") or []
    for part in parts:
        part_mime = part.get("mimeType", "")
        if part_mime == "text/plain":
            raw = part.get("body", {}).get("data")
            if raw:
                return _decode_b64(raw)
    for part in parts:
        if part.get("mimeType") == "text/html":
            raw = part.get("body", {}).get("data")
            if raw:
                return _decode_b64(raw)
        nested = _extract_body(part)
        if nested:
            return nested
    return ""


def _decode_b64(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


async def mark_processed(gmail_conf: dict, message_id: str) -> None:
    token = await ensure_access_token(gmail_conf)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    label_id = await _ensure_processed_label(token)
    async with httpx.AsyncClient(timeout=15.0) as client:
        await client.post(
            f"{GMAIL_BASE}/messages/{message_id}/modify",
            headers=headers,
            json={"addLabelIds": [label_id], "removeLabelIds": ["UNREAD"]},
        )


async def _ensure_processed_label(token: str) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(f"{GMAIL_BASE}/labels", headers=headers)
        response.raise_for_status()
        for label in response.json().get("labels", []):
            if label.get("name") == PROCESSED_LABEL:
                return label["id"]
        create = await client.post(
            f"{GMAIL_BASE}/labels",
            headers={**headers, "Content-Type": "application/json"},
            json={
                "name": PROCESSED_LABEL,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        create.raise_for_status()
        return create.json()["id"]


def message_received_at(message: dict) -> datetime | None:
    internal = message.get("internalDate")
    if internal is not None:
        try:
            return datetime.fromtimestamp(int(internal) / 1000, tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            pass
    headers = {
        h["name"].lower(): h["value"]
        for h in message.get("payload", {}).get("headers", [])
        if h.get("name") and h.get("value")
    }
    date_header = headers.get("date")
    if not date_header:
        return None
    try:
        dt = parsedate_to_datetime(date_header)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        return None


def _message_within_max_age(message: dict, *, max_age_days: int) -> bool:
    received = message_received_at(message)
    if received is None:
        return True
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    return received >= cutoff
