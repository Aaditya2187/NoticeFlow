from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1
from secondbrain.extraction.normalize import apply_validation


def test_registration_items_pass_validation():
    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="event",
                title="Case Comp Finals",
                category="hackathon",
                ends_at="2026-06-20T14:00:00+05:30",
                item_role="main",
            ),
            ExtractionItemV1(
                kind="deadline",
                title="Register: Case Comp Finals",
                category="form",
                ends_at="2026-06-15T23:59:00+05:30",
                item_role="registration",
            ),
        ],
    )
    validated, _ = apply_validation(result, source_text="Register by 15 June. Finals on 20 June.")
    assert len(validated.items) == 2
    roles = {i.item_role for i in validated.items}
    assert roles == {"main", "registration"}
