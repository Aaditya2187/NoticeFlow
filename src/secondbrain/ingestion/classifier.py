"""Classify ingestion source type from MIME and caption."""

from typing import Literal

SourceType = Literal[
    "whatsapp_screenshot",
    "poster",
    "pdf",
    "plain_text",
    "instagram_screenshot",
    "instagram_link",
]


def classify_image(caption: str | None) -> SourceType:
    text = (caption or "").lower()
    if any(k in text for k in ("instagram", "insta", "#ig", "ig story", "ig post")):
        return "instagram_screenshot"
    if any(k in text for k in ("whatsapp", "wa ", "forwarded")):
        return "whatsapp_screenshot"
    return "poster"


def classify_document(mime_type: str, filename: str | None, caption: str | None) -> SourceType:
    name = (filename or "").lower()
    if mime_type == "application/pdf" or name.endswith(".pdf"):
        return "pdf"
    if mime_type.startswith("image/"):
        return classify_image(caption)
    return "poster"


def mime_from_filename(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return "application/pdf"
    if lower.endswith(".png"):
        return "image/png"
    if lower.endswith(".webp"):
        return "image/webp"
    if lower.endswith(".gif"):
        return "image/gif"
    return "image/jpeg"
