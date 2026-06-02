import json
from pathlib import Path

import pytest

from secondbrain.extraction.normalize import apply_validation
from secondbrain.extraction.schemas_v1 import ExtractionResultV1

GOLDEN_DIR = Path(__file__).parent / "golden"


def _golden_cases():
    for expected_path in GOLDEN_DIR.rglob("*.expected.json"):
        stem = expected_path.name.replace(".expected.json", "")
        parent = expected_path.parent
        raw_json = parent / f"{stem}.raw.json"
        if raw_json.exists():
            yield stem, raw_json, expected_path


@pytest.mark.parametrize("name,raw_path,expected_path", list(_golden_cases()))
def test_golden_normalize(name: str, raw_path: Path, expected_path: Path):
    raw_payload = json.loads(raw_path.read_text(encoding="utf-8"))
    expected = json.loads(expected_path.read_text(encoding="utf-8"))

    result = ExtractionResultV1.model_validate(raw_payload)
    validated, _overall = apply_validation(result)

    assert len(validated.items) == len(expected["items"])
    for got, want in zip(validated.items, expected["items"], strict=True):
        assert got.title == want["title"]
        assert got.category == want["category"]
        if want.get("venue"):
            assert got.venue == want["venue"]
        assert got.for_user == want.get("for_user", True)
