"""Enqueue background extraction jobs."""

import logging
import uuid

from arq import create_pool
from arq.connections import RedisSettings

from secondbrain.config import get_settings

logger = logging.getLogger(__name__)


async def enqueue_extraction(ingestion_id: uuid.UUID, chat_id: int) -> bool:
    settings = get_settings()
    try:
        redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await redis.enqueue_job(
            "extract_ingestion_job",
            str(ingestion_id),
            chat_id,
        )
        await redis.close()
        return True
    except Exception as exc:
        logger.warning("Could not enqueue to Redis (%s), will extract inline", exc)
        return False


async def enqueue_calendar_sync(task_id: uuid.UUID, action: str = "upsert") -> bool:
    settings = get_settings()
    try:
        redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await redis.enqueue_job("sync_task_to_calendar_job", str(task_id), action)
        await redis.close()
        return True
    except Exception as exc:
        logger.warning("Could not enqueue calendar sync (%s)", exc)
        return False
