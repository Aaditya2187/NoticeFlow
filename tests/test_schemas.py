from secondbrain.extraction.schemas_v1 import ExtractionResultV1


def test_extraction_schema_defaults():
    result = ExtractionResultV1(source_type="plain_text")
    assert result.schema_version == "1"
    assert result.items == []
