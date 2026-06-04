import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.task import Task
from secondbrain.extraction.normalize import resolve_ends_at
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_from_extraction(
        self,
        user_id: uuid.UUID,
        ingestion_id: uuid.UUID,
        result: ExtractionResultV1,
        date_overrides: dict[int, str] | None = None,
        item_indices: set[int] | None = None,
    ) -> list[Task]:
        tasks: list[Task] = []
        for idx, item in enumerate(result.items):
            if item_indices is not None and idx not in item_indices:
                continue
            if item.kind == "info_only":
                continue
            task = self._item_to_task(user_id, ingestion_id, item, idx, date_overrides)
            if task:
                self._session.add(task)
                tasks.append(task)
        await self._session.flush()
        return tasks

    def _item_to_task(
        self,
        user_id: uuid.UUID,
        ingestion_id: uuid.UUID,
        item: ExtractionItemV1,
        index: int,
        date_overrides: dict[int, str] | None,
    ) -> Task | None:
        ends_at = resolve_ends_at(item, date_overrides, index)
        starts_at = None
        if item.starts_at:
            from secondbrain.extraction.normalize import parse_iso_datetime

            starts_at = parse_iso_datetime(item.starts_at, item.timezone)

        return Task(
            user_id=user_id,
            ingestion_id=ingestion_id,
            title=item.title.strip()[:512],
            category=item.category,
            status="active",
            starts_at=starts_at,
            ends_at=ends_at,
            venue=item.venue,
            organizer=item.organizer,
            action_required=item.action_required,
            registration_url=item.registration_url,
            urgency=item.urgency,
            metadata_={
                "kind": item.kind,
                "item_role": item.item_role,
                "summary": item.summary,
                "evidence_quotes": item.evidence_quotes,
                "confidence": item.confidence,
                "audience_groups": item.audience_groups,
                "event_tags": item.event_tags,
                "eligibility_notes": item.eligibility_notes,
            },
        )

    async def list_upcoming(
        self,
        user_id: uuid.UUID,
        *,
        days: int | None = 14,
        limit: int = 50,
    ) -> list[Task]:
        now = datetime.now(timezone.utc)
        filters = [
            Task.user_id == user_id,
            Task.status == "active",
            Task.ends_at.is_not(None),
            Task.ends_at >= now,
        ]
        if days is not None:
            filters.append(Task.ends_at <= now + timedelta(days=days))
        result = await self._session.execute(
            select(Task).where(*filters).order_by(Task.ends_at.asc()).limit(limit)
        )
        return list(result.scalars().all())
