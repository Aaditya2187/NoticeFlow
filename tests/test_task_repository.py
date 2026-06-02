from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from secondbrain.db.repositories.task import TaskRepository
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


@pytest.mark.asyncio
async def test_create_from_extraction_skips_info_only():
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()

    repo = TaskRepository(session)
    user_id = __import__("uuid").uuid4()
    ingestion_id = __import__("uuid").uuid4()

    result = ExtractionResultV1(
        source_type="plain_text",
        items=[
            ExtractionItemV1(
                kind="info_only",
                title="FYI",
                category="other",
            ),
            ExtractionItemV1(
                kind="deadline",
                title="Quiz",
                category="quiz",
                ends_at="2026-12-01T18:30:00+00:00",
                confidence=0.9,
                evidence_quotes=["Quiz on 1 Dec"],
            ),
        ],
    )

    tasks = await repo.create_from_extraction(user_id, ingestion_id, result)
    assert len(tasks) == 1
    assert tasks[0].title == "Quiz"
    assert tasks[0].ends_at is not None
