"""Tests for /api/ai. The real AI is never called: a fake provider stands in."""

import pytest

from backend.app.ai import base
from backend.app.ai.fake import FakeProvider

KEY = "test-key-123"


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_MODEL", "test-model")


def use_provider(monkeypatch, provider):
    monkeypatch.setattr("backend.app.api.ai.get_provider", lambda **kwargs: provider)


def test_status_never_shows_the_key(client, settings):
    response = client.get("/api/ai/status")
    assert response.status_code == 200
    assert response.json() == {"provider": "gemini", "model": "test-model", "key_set": True}
    assert KEY not in response.text


def test_status_without_a_key(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.get("/api/ai/status").json()["key_set"] is False


def test_connection_test_success(client, monkeypatch):
    fake = FakeProvider(answer={"status": "ok", "reply": "Hello, QA!"})
    use_provider(monkeypatch, fake)
    response = client.post("/api/ai/test")
    assert response.status_code == 200
    assert response.json() == {"provider": "fake", "reply": "Hello, QA!"}
    assert len(fake.calls) == 1


@pytest.mark.parametrize(
    "error, code",
    [
        (base.AINotConfiguredError("No Gemini API key is set."), 503),
        (base.AIAuthError("Gemini rejected the API key."), 502),
        (base.AIRateLimitError("The Gemini free quota is used up for now."), 429),
        (base.AIUnavailableError("Cannot reach Gemini."), 503),
        (base.AIBadResponseError("Gemini gave an answer that could not be read."), 502),
    ],
)
def test_connection_test_errors(client, monkeypatch, error, code):
    use_provider(monkeypatch, FakeProvider(error=error))
    response = client.post("/api/ai/test")
    assert response.status_code == code
    assert response.json()["detail"] == str(error)


def test_connection_test_when_not_configured(client, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    response = client.post("/api/ai/test")
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_connection_test_uses_the_short_timeout(client, monkeypatch):
    asked = {}

    def fake_get_provider(**kwargs):
        asked.update(kwargs)
        return FakeProvider(answer={"status": "ok", "reply": "hi"})

    monkeypatch.setattr("backend.app.api.ai.get_provider", fake_get_provider)
    client.post("/api/ai/test")
    assert asked == {"timeout": 30}
