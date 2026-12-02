"""Tests for reading the AI settings."""

from backend.app.core.config import get_ai_settings


def test_settings_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", " Gemini ")
    monkeypatch.setenv("GEMINI_API_KEY", " abc123 ")
    monkeypatch.setenv("GEMINI_MODEL", "some-model")
    settings = get_ai_settings()
    assert settings.provider == "gemini"
    assert settings.gemini_api_key == "abc123"
    assert settings.gemini_model == "some-model"


def test_missing_settings_have_safe_defaults(monkeypatch):
    for name in ("AI_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    settings = get_ai_settings()
    assert settings.provider == "gemini"
    assert settings.gemini_api_key == ""
    assert settings.gemini_model == ""
