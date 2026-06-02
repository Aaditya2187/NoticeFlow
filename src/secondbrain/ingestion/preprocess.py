"""Image/PDF preprocessing before Gemini extraction."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass

from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

MAX_DIMENSION = 2048
JPEG_QUALITY = 85
PDF_TEXT_MIN_CHARS = 200


@dataclass
class PreparedMedia:
    image_bytes: bytes | None
    image_mime: str
    source_text: str | None
    filename: str


def preprocess_image(data: bytes, mime_type: str = "image/jpeg") -> PreparedMedia:
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")

    width, height = img.size
    if max(width, height) > MAX_DIMENSION:
        scale = MAX_DIMENSION / max(width, height)
        img = img.resize((int(width * scale), int(height * scale)), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return PreparedMedia(
        image_bytes=buf.getvalue(),
        image_mime="image/jpeg",
        source_text=None,
        filename="image.jpg",
    )


def extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts: list[str] = []
    for page in reader.pages[:5]:
        text = page.extract_text() or ""
        parts.append(text)
    return "\n".join(parts).strip()


def preprocess_pdf(data: bytes) -> PreparedMedia:
    text = extract_pdf_text(data)
    if len(text) >= PDF_TEXT_MIN_CHARS:
        return PreparedMedia(
            image_bytes=None,
            image_mime="application/pdf",
            source_text=text,
            filename="document.pdf",
        )
    logger.info("PDF has little text (%s chars); user may need a screenshot", len(text))
    return PreparedMedia(
        image_bytes=None,
        image_mime="application/pdf",
        source_text=text or None,
        filename="document.pdf",
    )


def preprocess_upload(data: bytes, mime_type: str, filename: str) -> PreparedMedia:
    if mime_type == "application/pdf" or filename.lower().endswith(".pdf"):
        return preprocess_pdf(data)
    if mime_type.startswith("image/") or filename.lower().endswith(
        (".jpg", ".jpeg", ".png", ".webp", ".gif")
    ):
        return preprocess_image(data, mime_type)
    return preprocess_image(data, "image/jpeg")
