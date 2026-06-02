import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.config import get_settings
from secondbrain.db.models.task import Task
from secondbrain.db.models.user import User
from secondbrain.bot.queue import enqueue_calendar_sync
from secondbrain.db.repositories.ingestion import IngestionRepository
from secondbrain.db.repositories.task import TaskRepository
from secondbrain.domain.reminder_service import ReminderService
from secondbrain.extraction.schemas_v1 import ExtractionResultV1


class TaskService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._tasks = TaskRepository(session)
        self._ingestions = IngestionRepository(session)
        self._reminders = ReminderService(session)

    async def commit_ingestion(
        self,
        user_id: uuid.UUID,
        ingestion_id: uuid.UUID,
        date_overrides: dict[int, str] | None = None,
        item_indices: set[int] | None = None,
    ) -> list[Task]:
        ingestion = await self._ingestions.get_by_id(ingestion_id)
        if ingestion is None or ingestion.user_id != user_id:
            raise ValueError("Ingestion not found")
        if ingestion.status != "awaiting_confirmation":
            raise ValueError("Ingestion is not awaiting confirmation")

        extraction = await self._ingestions.get_extraction(ingestion_id)
        if extraction is None:
            raise ValueError("No extraction result")

        parsed = ExtractionResultV1.model_validate(extraction.structured)
        tasks = await self._tasks.create_from_extraction(
            user_id=user_id,
            ingestion_id=ingestion_id,
            result=parsed,
            date_overrides=date_overrides,
            item_indices=item_indices,
        )
        await self._ingestions.mark_committed(ingestion)

        user_result = await self._session.get(User, user_id)
        if user_result and tasks:
            await self._reminders.schedule_for_tasks(user_result, tasks)

        # Commit before enqueue so the worker can load tasks (middleware commits later too).
        await self._session.commit()

        if user_result and tasks and get_settings().enable_calendar_sync:
            for task in tasks:
                await enqueue_calendar_sync(task.id, "upsert")

        return tasks

    async def list_upcoming(self, user_id: uuid.UUID, *, days: int | None = 14) -> list[Task]:
        return await self._tasks.list_upcoming(user_id, days=days)
