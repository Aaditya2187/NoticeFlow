from __future__ import annotations

import re

import httpx

URL_RE = re.compile(r"(https?://[^\s]+)", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

INSTAGRAM_HOSTS = ("instagram.com", "instagr.am")

from secondbrain.bot.copy import divider, header, muted

MSG_INSTAGRAM_LINK = (
    f"{header('Instagram links')}\n"
    f"{divider()}\n"
    f"{muted('Instagram does not expose post text to bots.')}\n\n"
    "Send a <b>screenshot</b> of the post instead, or upload the image.\n\n"
    "Caption: <code>instagram</code>"
)


class InstagramLinkError(RuntimeError):
    """Raised when user pastes an Instagram URL instead of a screenshot."""

    def __init__(self, user_message: str) -> None:
        super().__init__(user_message)
        self.user_message = user_message


def is_instagram_url(url: str) -> bool:
    lowered = url.lower()
    return any(host in lowered for host in INSTAGRAM_HOSTS)


def first_url(text: str) -> str | None:
    match = URL_RE.search(text)
    if not match:
        return None
    return match.group(1).rstrip(").,!?")


def source_type_for_url(url: str) -> str:
    if is_instagram_url(url):
        return "instagram_link"
    return "web_link"


async def fetch_notice_text(url: str) -> str:
    if is_instagram_url(url):
        raise InstagramLinkError(MSG_INSTAGRAM_LINK)

    timeout = httpx.Timeout(10.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        from secondbrain.branding import USER_AGENT

        response = await client.get(url, headers={"User-Agent": USER_AGENT})
        response.raise_for_status()
    text = response.text
    text = TAG_RE.sub(" ", text)
    text = WS_RE.sub(" ", text).strip()
    if len(text) < 80:
        raise RuntimeError("Could not extract readable text from that link.")
    return text[:12000]
