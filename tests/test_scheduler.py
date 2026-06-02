from datetime import datetime, timezone

from secondbrain.db.models.task import Task
from secondbrain.reminders.scheduler import build_reminder_schedule


def test_build_reminder_schedule_24h_and_2h():
    ends_at = datetime(2026, 6, 10, 18, 30, tzinfo=timezone.utc)
    now = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
    task = Task(
        title="Quiz",
        category="quiz",
        status="active",
        ends_at=ends_at,
        user_id=__import__("uuid").uuid4(),
    )
    schedule = build_reminder_schedule(
        task,
        user_timezone="Asia/Kolkata",
        preference_offsets=["-24h", "-2h"],
        include_morning_of=False,
        now=now,
    )
    templates = {t for t, _ in schedule}
    assert "before_24h" in templates
    assert "before_2h" in templates
    assert all(fire > now for _, fire in schedule)


def test_morning_of_only_if_due_after_10am_ist():
    # 6pm IST = 12:30 UTC on same calendar day
    ends_at = datetime(2026, 6, 10, 12, 30, tzinfo=timezone.utc)
    now = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
    task = Task(
        title="Workshop",
        category="workshop",
        status="active",
        ends_at=ends_at,
        user_id=__import__("uuid").uuid4(),
    )
    schedule = build_reminder_schedule(
        task,
        user_timezone="Asia/Kolkata",
        preference_offsets=[],
        include_morning_of=True,
        now=now,
    )
    assert any(t == "morning_of" for t, _ in schedule)
