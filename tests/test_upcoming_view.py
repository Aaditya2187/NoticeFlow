import uuid
from datetime import datetime, timedelta, timezone

from secondbrain.bot.upcoming_view import (
    VIEW_BY_TYPE,
    VIEW_TIMELINE,
    filter_tasks,
    format_upcoming_message,
)
from secondbrain.db.models.task import Task


def _task(
    title: str,
    category: str,
    *,
    hours: float,
    venue: str | None = None,
) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title=title,
        category=category,
        status="active",
        ends_at=now + timedelta(hours=hours),
        venue=venue,
        metadata_={},
    )


def test_filter_by_quiz():
    tasks = [_task("Q1", "quiz", hours=24), _task("A1", "assignment", hours=48)]
    filtered = filter_tasks(tasks, "quiz")
    assert len(filtered) == 1
    assert filtered[0].title == "Q1"


def test_timeline_groups_by_day():
    tasks = [
        _task("Morning quiz", "quiz", hours=2),
        _task("Evening lab", "workshop", hours=10),
        _task("Next week exam", "exam", hours=200),
    ]
    msg = format_upcoming_message(
        tasks,
        range_label="2 weeks",
        cat_key="all",
        view_key=VIEW_TIMELINE,
    )
    assert "Today" in msg or "Tomorrow" in msg
    assert "Morning quiz" in msg


def test_by_type_sections():
    tasks = [
        _task("Quiz 1", "quiz", hours=5),
        _task("HW 2", "assignment", hours=20),
        _task("Hackathon", "hackathon", hours=40),
    ]
    msg = format_upcoming_message(
        tasks,
        range_label="2 weeks",
        cat_key="all",
        view_key=VIEW_BY_TYPE,
    )
    assert "Quizzes" in msg
    assert "Assignments" in msg
    assert "Comps" in msg


def test_empty_filter_message():
    tasks = [_task("Only quiz", "quiz", hours=5)]
    msg = format_upcoming_message(
        tasks,
        range_label="2 weeks",
        cat_key="exam",
        view_key=VIEW_TIMELINE,
    )
    assert "No" in msg
    assert "exams" in msg.lower()
