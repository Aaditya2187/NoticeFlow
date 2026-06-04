from secondbrain.domain.personalization import (
    PersonalizationContext,
    choose_indices,
    profile_filter_available,
    ui_show_all,
)
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def _item(title: str, *, for_user: bool = True, groups: list[str] | None = None):
    return ExtractionItemV1(
        kind="event",
        title=title,
        category="other",
        ends_at="2026-06-01T18:00:00+05:30",
        for_user=for_user,
        audience_groups=groups or [],
    )


def test_profile_filter_hides_non_matching():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            _item("Talk A", for_user=True),
            _item("Talk B", for_user=False),
            _item("Workshop", for_user=True),
        ],
    )
    ctx = PersonalizationContext(group=None, show_all=False, has_profile=True)
    decision = choose_indices(result, ctx)
    assert decision.indices == [0, 2]
    assert decision.hidden_count == 1
    assert decision.profile_filtered is True


def test_show_all_returns_everything():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[_item("A", for_user=False), _item("B", for_user=True)],
    )
    ctx = PersonalizationContext(group=None, show_all=True, has_profile=True)
    decision = choose_indices(result, ctx)
    assert decision.indices == [0, 1]
    assert decision.hidden_count == 0
    assert decision.profile_filtered is False


def test_profile_filter_available_when_some_not_for_user():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[_item("A", for_user=True), _item("B", for_user=False)],
    )
    assert profile_filter_available(result, True) is True
    assert profile_filter_available(result, False) is False


def test_ui_show_all_reads_false_explicitly():
    assert ui_show_all({"show_all": False}) is False
    assert ui_show_all({"show_all": True}) is True
    assert ui_show_all({}) is True
