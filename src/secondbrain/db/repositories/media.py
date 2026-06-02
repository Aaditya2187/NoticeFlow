import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from secondbrain.db.models.media_object import MediaObject


class MediaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        ingestion_id: uuid.UUID,
        storage_key: str,
        mime_type: str,
        byte_size: int,
        role: str = "primary",
    ) -> MediaObject:
        media = MediaObject(
            ingestion_id=ingestion_id,
            storage_key=storage_key,
            mime_type=mime_type,
            byte_size=byte_size,
            role=role,
        )
        self._session.add(media)
        await self._session.flush()
        return media

    async def get_primary(self, ingestion_id: uuid.UUID) -> MediaObject | None:
        result = await self._session.execute(
            select(MediaObject)
            .where(MediaObject.ingestion_id == ingestion_id, MediaObject.role == "primary")
            .limit(1)
        )
        return result.scalar_one_or_none()
