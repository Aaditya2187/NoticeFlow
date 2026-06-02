from aiogram import Router

from secondbrain.bot.handlers.extension import router as extension_router
from secondbrain.bot.handlers.digest import router as digest_router
from secondbrain.bot.handlers.connect import router as connect_router
from secondbrain.bot.handlers.confirm import router as confirm_router
from secondbrain.bot.handlers.calendar import router as calendar_router
from secondbrain.bot.handlers.help import router as help_router
from secondbrain.bot.handlers.ingest import router as ingest_router
from secondbrain.bot.handlers.media import router as media_router
from secondbrain.bot.handlers.start import router as start_router
from secondbrain.bot.handlers.tailor import router as tailor_router
from secondbrain.bot.handlers.reminders import router as reminders_router
from secondbrain.bot.handlers.upcoming import router as upcoming_router


def setup_routers() -> Router:
    root = Router()
    root.include_router(start_router)
    root.include_router(help_router)
    root.include_router(connect_router)
    root.include_router(digest_router)
    root.include_router(extension_router)
    root.include_router(tailor_router)
    root.include_router(upcoming_router)
    root.include_router(confirm_router)
    root.include_router(calendar_router)
    root.include_router(reminders_router)
    root.include_router(media_router)
    # Text ingest last — catches non-command messages
    root.include_router(ingest_router)
    return root
