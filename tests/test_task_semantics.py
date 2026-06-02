import uuid
from datetime import datetime, timedelta, timezone

from secondbrain.bot.upcoming_view import filter_tasks, format_upcoming_message, VIEW_TIMELINE
from secondbrain.db.models.task import Task
from secondbrain.domain.task_semantics import infer_semantic_category


def _task(title: str, category: str, *, hours: float = 24, tags: list[str] | None = None) -> Task:
    return Task(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        title=title,
        category=category,
        status="active",
        ends_at=datetime.now(timezone.utc) + timedelta(hours=hours),
        metadata_={"event_tags": tags or []},
    )


def test_infer_comp_from_title():
    task = _task("Inter-IIT coding competition finals", "other")
    assert infer_semantic_category(task) == "hackathon"


def test_infer_workshop_from_wording():
    task = _task("Python hands-on bootcamp", "club")
    assert infer_semantic_category(task) == "workshop"


def test_infer_club_fest():
    task = _task("Rendezvous cultural night", "other")
    assert infer_semantic_category(task) == "club"


def test_filter_uses_semantics():
    tasks = [
        _task("Case study competition", "other"),
        _task("COL100 quiz", "quiz"),
    ]
    comps = filter_tasks(tasks, "hack")
    assert len(comps) == 1
    assert "competition" in comps[0].title.lower()


def test_assignment_stored_category():
    tasks = [_task("Q1", "quiz", hours=24), _task("A1", "assignment", hours=48)]
    filtered = filter_tasks(tasks, "quiz")
    assert len(filtered) == 1
