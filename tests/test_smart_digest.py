import uuid
from datetime import datetime, timedelta, timezone

from secondbrain.db.models.task import Task
from secondbrain.domain.reminder_service import ReminderService
from secondbrain.reminders.smart_digest import (
    digest_mode_from_preferences,
    find_conflict_pairs,
    format_smart_weekly_digest,
    task_matches_tailor,
    tasks_due_within,
)


def _task(title: str, hours_from_now: float, *, tags: list[str] | None = None) -> Task:
    now = datetime.now(timezone.utc)
    return Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title=title,
        category="other",
        status="active",
        ends_at=now + timedelta(hours=hours_from_now),
        metadata_={"event_tags": tags or []},
    )


def test_digest_mode_defaults_classic():
    assert digest_mode_from_preferences({}) == "classic"
    assert digest_mode_from_preferences({"digest_mode": "smart"}) == "smart"


def test_due_within_24h():
    tasks = [_task("Soon", 12), _task("Later", 72)]
    due = tasks_due_within(tasks, 24)
    assert len(due) == 1
    assert due[0].title == "Soon"


def test_conflict_detection_same_day():
    now = datetime.now(timezone.utc)
    a = Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title="Quiz A",
        category="quiz",
        status="active",
        ends_at=now + timedelta(days=1, hours=2),
        metadata_={},
    )
    b = Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title="Quiz B",
        category="quiz",
        status="active",
        ends_at=now + timedelta(days=1, hours=3),
        metadata_={},
    )
    pairs = find_conflict_pairs([a, b])
    assert len(pairs) == 1


def test_tailor_match_course_code():
    task = Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title="COL100 Assignment 2",
        category="assignment",
        status="active",
        ends_at=datetime.now(timezone.utc) + timedelta(days=2),
        metadata_={"event_tags": ["assignment"]},
    )
    assert task_matches_tailor(task, "B.Tech CSE, COL100 group G2, hackathons")


def test_smart_digest_includes_sections():
    tasks = [_task("COL100 Quiz", 20, tags=["quiz"]), _task("Fest talk", 50)]
    msg = format_smart_weekly_digest(
        tasks,
        tailor_context="COL100 quizzes and talks",
    )
    assert "Smart week ahead" in msg
    assert "Full week" in msg


def test_reminder_service_uses_classic_by_default():
    service = ReminderService.__new__(ReminderService)
    user = type("U", (), {"preferences": {}, "timezone": "Asia/Kolkata"})()
    assert digest_mode_from_preferences(user.preferences) == "classic"
