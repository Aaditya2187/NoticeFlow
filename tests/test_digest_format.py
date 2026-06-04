from datetime import datetime, timezone

from secondbrain.db.models.task import Task
from secondbrain.reminders.formatters import format_weekly_digest


def test_digest_empty():
    msg = format_weekly_digest([])
    assert "Nothing due" in msg
    assert "week ahead" in msg.lower()


def test_digest_lists_tasks():
    task = Task(
        title="COL100 Quiz",
        category="quiz",
        status="active",
        ends_at=datetime(2026, 6, 10, 18, 30, tzinfo=timezone.utc),
        user_id=__import__("uuid").uuid4(),
    )
    msg = format_weekly_digest([task])
    assert "COL100 Quiz" in msg
    assert "1" in msg
