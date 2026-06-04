"""Extraction JSON schema v1 (week 2+)."""

from typing import Literal

from pydantic import BaseModel, Field


class DateAlternative(BaseModel):
    value: str
    label: str
    reason: str


class EndsAtResolution(BaseModel):
    recommended: str
    recommended_label: str
    confidence: float = Field(ge=0, le=1)
    alternatives: list[DateAlternative] = Field(default_factory=list)
    raw_text: str | None = None
    is_ambiguous: bool = False


class ExtractionItemV1(BaseModel):
    kind: Literal["deadline", "event", "task", "info_only"]
    title: str
    category: Literal[
        "assignment",
        "quiz",
        "exam",
        "workshop",
        "hackathon",
        "club",
        "form",
        "meeting",
        "internship",
        "other",
    ]
    starts_at: str | None = None
    ends_at: str | None = None
    ends_at_resolution: EndsAtResolution | None = None
    timezone: str = "Asia/Kolkata"
    venue: str | None = None
    organizer: str | None = None
    action_required: str | None = None
    registration_url: str | None = None
    urgency: Literal["low", "medium", "high"] = "medium"
    confidence: float = Field(ge=0, le=1, default=0.5)
    evidence_quotes: list[str] = Field(default_factory=list)
    audience_groups: list[str] = Field(default_factory=list)
    event_tags: list[str] = Field(default_factory=list)
    for_user: bool = True
    eligibility_notes: str | None = None
    item_role: Literal["main", "registration", "submission"] = "main"
    summary: str | None = None


class ExtractionResultV1(BaseModel):
    schema_version: Literal["1"] = "1"
    source_type: Literal[
        "whatsapp_screenshot",
        "poster",
        "pdf",
        "plain_text",
        "gmail",
        "instagram_screenshot",
        "instagram_link",
        "web_link",
    ]
    items: list[ExtractionItemV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_summary: str = ""
