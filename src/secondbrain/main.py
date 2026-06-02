import logging

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from secondbrain import __version__
from secondbrain.api.routes.health import router as health_router
from secondbrain.api.routes.ingest import router as ingest_router
from secondbrain.api.routes.oauth import router as oauth_router
from secondbrain.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=__version__,
        description=f"Backend for {settings.app_name} Telegram bot and browser extension",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(oauth_router)
    app.include_router(ingest_router)
    return app


app = create_app()


def run_api() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    uvicorn.run(
        "secondbrain.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
    )


if __name__ == "__main__":
    run_api()
