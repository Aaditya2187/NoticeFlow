import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.calendar_event_mapping import CalendarEventMapping


class CalendarMappingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_task(self, task_id: uuid.UUID) -> CalendarEventMapping | None:
        result = await self._session.execute(
            select(CalendarEventMapping).where(
                CalendarEventMapping.task_id == task_id,
                CalendarEventMapping.provider == "google",
            )
        )
        return result.scalar_one_or_none()

    async def upsert_for_task(
        self,
        *,
        user_id: uuid.UUID,
        task_id: uuid.UUID,
        provider_event_id: str,
    ) -> CalendarEventMapping:
        mapping = await self.get_for_task(task_id)
        if mapping is None:
            mapping = CalendarEventMapping(
                user_id=user_id,
                task_id=task_id,
                provider="google",
                provider_event_id=provider_event_id,
            )
            self._session.add(mapping)
        else:
            mapping.provider_event_id = provider_event_id
        await self._session.flush()
        return mapping

    async def delete_for_task(self, task_id: uuid.UUID) -> None:
        mapping = await self.get_for_task(task_id)
        if mapping is not None:
            await self._session.delete(mapping)
