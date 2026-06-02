import pytest

from secondbrain.extraction.gemini_client import is_retryable_gemini_error, model_chain
from secondbrain.ingestion.url_text import InstagramLinkError, is_instagram_url
import secondbrain.config as config_module


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    config_module.get_settings.cache_clear()
    yield
    config_module.get_settings.cache_clear()


def test_is_retryable_503_message():
    assert is_retryable_gemini_error(RuntimeError("503 UNAVAILABLE high demand"))


def test_is_retryable_not_generic():
    assert not is_retryable_gemini_error(ValueError("bad input"))


def test_model_chain_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.0-flash")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gemini-2.5-flash-lite")
    assert model_chain() == ["gemini-2.0-flash", "gemini-2.5-flash-lite"]


def test_instagram_url_detected():
    assert is_instagram_url("https://www.instagram.com/p/ABC123/")


@pytest.mark.asyncio
async def test_instagram_fetch_raises():
    from secondbrain.ingestion.url_text import fetch_notice_text

    with pytest.raises(InstagramLinkError):
        await fetch_notice_text("https://instagram.com/reel/xyz")
