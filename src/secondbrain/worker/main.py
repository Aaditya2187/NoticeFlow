"""ARQ worker entrypoint (extraction + reminders)."""

import logging

from arq import cron
from arq.connections import RedisSettings

from secondbrain.config import get_settings
from secondbrain.worker.tasks import (
    dispatch_due_reminders,
    extract_ingestion_job,
    healthcheck_task,
    poll_gmail_job,
    sync_task_to_calendar_job,
    send_weekly_digest,
    EXTRACTION_MAX_TRIES,
)

logger = logging.getLogger(__name__)


async def startup(ctx: dict) -> None:
    logger.info("Worker started")


async def shutdown(ctx: dict) -> None:
    logger.info("Worker stopped")


extract_ingestion_job.__max_tries__ = EXTRACTION_MAX_TRIES  # type: ignore[attr-defined]


class WorkerSettings:
    functions = [
        healthcheck_task,
        extract_ingestion_job,
        sync_task_to_calendar_job,
        poll_gmail_job,
    ]
    cron_jobs = [
        cron(dispatch_due_reminders, minute=set(range(60)), second=0),
        cron(poll_gmail_job, minute=set(range(0, 60, 5)), second=30),
        # Sunday 09:00 IST = 03:30 UTC
        cron(send_weekly_digest, weekday=6, hour=3, minute=30, second=0),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_tries = EXTRACTION_MAX_TRIES


def run_worker() -> None:
    logging.basicConfig(level=get_settings().log_level)
    from arq import run_worker

    run_worker(WorkerSettings)


if __name__ == "__main__":
    run_worker()
