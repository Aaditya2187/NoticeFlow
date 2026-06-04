from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    app_name: str = "NoticeFlow"

    database_url: str = "postgresql+asyncpg://secondbrain:secondbrain@localhost:5432/secondbrain"
    redis_url: str = "redis://localhost:6379/0"

    telegram_bot_token: str = ""
    telegram_webhook_url: str = ""
    telegram_webhook_secret: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_models: str = "gemini-2.0-flash,gemini-2.5-flash-lite"

    storage_path: str = "data/uploads"
    storage_backend: str = "local"  # local | s3
    r2_endpoint: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = ""

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/oauth/google/callback"
    enable_calendar_sync: bool = False
    enable_gmail_sync: bool = False
    # Broad Gmail fetch; ingest decision uses email body + /tailor (see gmail_screen).
    gmail_poll_query: str = (
        "from:iitd.ac.in OR "
        "subject:(deadline OR due OR assignment OR quiz OR exam OR course OR lecture OR "
        "tutorial OR lab OR workshop OR hackathon OR competition OR talk OR seminar OR "
        "fest OR registration OR form OR symposium OR placement OR internship)"
    )
    gmail_poll_max_age_days: int = 4

    api_public_url: str = "http://localhost:8000"

    @property
    def gemini_models(self) -> list[str]:
        fallbacks = [m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()]
        chain = [self.gemini_model.strip()] if self.gemini_model.strip() else []
        for model in fallbacks:
            if model not in chain:
                chain.append(model)
        return chain or ["gemini-2.5-flash"]

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def use_telegram_polling(self) -> bool:
        return self.is_development and not self.telegram_webhook_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
