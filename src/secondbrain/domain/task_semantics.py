"""Infer display category from title, tags, and stored category."""

from __future__ import annotations

import re

from secondbrain.db.models.task import Task

# Maps filter keys (upcoming UI) → semantic buckets
FILTER_TO_SEMANTIC: dict[str, frozenset[str]] = {
    "all": frozenset(),
    "quiz": frozenset({"quiz"}),
    "asg": frozenset({"assignment"}),
    "exam": frozenset({"exam"}),
    "hack": frozenset({"hackathon"}),
    "wks": frozenset({"workshop"}),
    "club": frozenset({"club"}),
    "form": frozenset({"form", "meeting"}),
    "oth": frozenset({"internship", "other"}),
}

SEMANTIC_LABELS: dict[str, str] = {
    "assignment": "Assignments",
    "quiz": "Quizzes",
    "exam": "Exams",
    "workshop": "Workshops",
    "hackathon": "Comps",
    "club": "Clubs",
    "form": "Forms",
    "meeting": "Meetings",
    "internship": "Internships",
    "other": "Other",
}

SEMANTIC_ICONS: dict[str, str] = {
    "assignment": "📝",
    "quiz": "❓",
    "exam": "📋",
    "workshop": "🛠",
    "hackathon": "🏆",
    "club": "🎭",
    "form": "📄",
    "meeting": "👥",
    "internship": "💼",
    "other": "📌",
}

_TYPE_ORDER = (
    "exam",
    "quiz",
    "assignment",
    "hackathon",
    "workshop",
    "club",
    "form",
    "meeting",
    "internship",
    "other",
)

_KEYWORD_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("hackathon", ("hackathon", "ideathon", "datathon", "case comp", "case study comp", "coding comp", "competition", "contest", "pitch fest")),
    ("workshop", ("workshop", "bootcamp", "hands-on", "hands on", "tutorial session", "lab session", "skill session")),
    ("club", ("fest", "cultural", "society", "club", "bloc", "esports", "sports meet", "open mic", "conclave", "summit", "talk series", "rdv", "rendezvous")),
    ("exam", ("exam", "midsem", "mid-sem", "endsem", "end-sem", "end sem", "mid sem", "viva", "practical exam", "test —")),
    ("quiz", ("quiz", "mcq", "pop quiz", "class test")),
    ("assignment", ("assignment", "homework", "problem set", "ps ", "submission", "project due", "submit on", "due on moodle", "course project")),
    ("form", ("form fill", "google form", "registration form", "feedback form", "apply by", "application deadline", "register:", "register by", "registration closes", "last date to register")),
    ("meeting", ("meeting", "office hours", "oh ", "town hall", "info session")),
    ("internship", ("internship", "placement", "recruitment", "job drive", "ppo", "career fair")),
]

_WORD = re.compile(r"[a-z0-9]+")


def _haystack(task: Task) -> str:
    tags = task.metadata_.get("event_tags") or []
    parts = [
        task.title,
        task.category,
        task.action_required or "",
        task.organizer or "",
        " ".join(str(t) for t in tags),
    ]
    return " ".join(parts).lower()


def infer_semantic_category(task: Task) -> str:
    """Best-effort type from wording; falls back to stored category."""
    text = _haystack(task)
    scores: dict[str, int] = {key: 0 for key, _ in _KEYWORD_RULES}
    scores.setdefault(task.category, 0)
    scores[task.category] += 2

    for bucket, phrases in _KEYWORD_RULES:
        for phrase in phrases:
            if phrase in text:
                scores[bucket] = scores.get(bucket, 0) + len(phrase.split()) + 1

    best = max(scores, key=scores.get)
    if scores[best] <= 0:
        return task.category if task.category in SEMANTIC_LABELS else "other"
    return best


def semantic_filter_counts(tasks: list[Task]) -> dict[str, int]:
    """Counts per upcoming filter key (quiz, asg, …)."""
    counts: dict[str, int] = {}
    for task in tasks:
        sem = infer_semantic_category(task)
        for filter_key, buckets in FILTER_TO_SEMANTIC.items():
            if filter_key == "all":
                continue
            if sem in buckets:
                counts[filter_key] = counts.get(filter_key, 0) + 1
                break
        else:
            if sem in FILTER_TO_SEMANTIC["oth"]:
                counts["oth"] = counts.get("oth", 0) + 1
    return counts


def task_matches_filter(task: Task, filter_key: str) -> bool:
    if filter_key == "all":
        return True
    sem = infer_semantic_category(task)
    allowed = FILTER_TO_SEMANTIC.get(filter_key, frozenset())
    return sem in allowed


def type_display_order() -> tuple[str, ...]:
    return _TYPE_ORDER
