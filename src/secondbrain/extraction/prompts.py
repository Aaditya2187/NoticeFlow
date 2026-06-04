from functools import lru_cache
from pathlib import Path

PROMPT_VERSION = "extract_v2"
_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


@lru_cache
def load_system_prompt() -> str:
    path = _PROMPTS_DIR / f"{PROMPT_VERSION}.txt"
    return path.read_text(encoding="utf-8")


def build_user_prompt(
    source_text: str,
    received_at_iso: str,
    user_timezone: str,
    source_type: str,
    *,
    user_context: str | None = None,
) -> str:
    parts = [
        f"source_type: {source_type}",
        f"received_at: {received_at_iso}",
        f"user_timezone: {user_timezone}",
    ]
    if source_type == "plain_text":
        parts.append(
            "input_mode: casual — user may send one short line with typos "
            '(e.g. "Qu9z on 12th june", "assignment tmrw"). Normalize title and extract date.'
        )
    elif source_type == "gmail":
        parts.append(
            "input_mode: gmail — full email with Subject line. "
            "Populate raw_summary and per-item summary fields when the message explains each event."
        )
    if user_context:
        parts.append(f"\n--- USER CONTEXT ---\n{user_context}")
    parts.append(f"\n--- SOURCE TEXT ---\n{source_text}")
    return "\n".join(parts)
