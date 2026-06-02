"""Persistent /tailor profile — one free-text block used on every extraction."""

from __future__ import annotations

from dataclasses import dataclass

from secondbrain.db.models.user import User

TAILOR_KEY = "tailor"


@dataclass
class TailorProfile:
    """User-written background; Gemini reads this on every notice."""

    context: str = ""

    def to_dict(self) -> dict:
        return {"context": self.context}

    @classmethod
    def from_dict(cls, data: dict | None) -> TailorProfile:
        if not data:
            return cls()
        notes_legacy = (data.get("notes") or "").strip()
        context = (data.get("context") or notes_legacy or "").strip()

        # Fold deprecated structured fields into the paragraph (one-time on read).
        legacy_lines: list[str] = []
        group = (data.get("group") or "").strip()
        if group:
            legacy_lines.append(f"Tutorial/exam group: {group}")
        roll = (data.get("roll_number") or "").strip()
        if roll:
            legacy_lines.append(f"Roll number: {roll}")
        subjects = data.get("subject_groups") or {}
        if subjects:
            pairs = ", ".join(f"{k}={v}" for k, v in sorted(subjects.items()))
            legacy_lines.append(f"Groups by course: {pairs}")
        interests = data.get("interests") or []
        if interests:
            legacy_lines.append(
                "Interests: " + ", ".join(str(v).strip() for v in interests if str(v).strip())
            )
        if legacy_lines:
            block = "\n".join(legacy_lines)
            if context:
                if block not in context:
                    context = f"{context.rstrip()}\n\n{block}"
            else:
                context = block

        return cls(context=context)

    def is_configured(self) -> bool:
        return bool(self.context.strip())


def get_tailor(user: User) -> TailorProfile:
    prefs = user.preferences or {}
    raw = prefs.get(TAILOR_KEY)
    if isinstance(raw, dict) and raw:
        return TailorProfile.from_dict(raw)

    # Very old prefs before tailor dict existed.
    legacy_group = (prefs.get("group_number") or "").strip()
    legacy_interests = prefs.get("interests") or []
    lines: list[str] = []
    if legacy_group:
        lines.append(f"Tutorial/exam group: {legacy_group}")
    if legacy_interests:
        lines.append(
            "Interests: "
            + ", ".join(str(v).strip() for v in legacy_interests if str(v).strip())
        )
    if lines:
        return TailorProfile(context="\n".join(lines))
    return TailorProfile()


def save_tailor(user: User, profile: TailorProfile) -> dict:
    prefs = dict(user.preferences or {})
    prefs[TAILOR_KEY] = profile.to_dict()
    return prefs


def build_extraction_context(user: User, *, message_hint: str | None = None) -> str | None:
    """Tailor paragraph + optional one-notice hint for Gemini."""
    profile = get_tailor(user)
    blocks: list[str] = []

    if profile.context:
        blocks.append(
            "USER BACKGROUND (read carefully — groups, roll numbers, courses, interests, "
            "and what to ignore may all appear here in the user's own words):\n"
            f"{profile.context}"
        )

    if message_hint:
        blocks.append(
            "FOR THIS NOTICE ONLY (override or narrow the background for this single message):\n"
            f"{message_hint}"
        )

    if not blocks:
        return None

    blocks.append(
        "Use the background to set for_user on each event (true/false). "
        "Set audience_groups when the notice splits by section or group. "
        "Always copy venue/room/hall into venue when stated."
    )
    return "\n\n".join(blocks)
