"""Tests for /api/projects/{id}/analysis. A fake provider stands in for the real AI."""

import pytest

from backend.app.ai import base
from backend.app.ai.fake import FakeProvider

AI_ANSWER = {
    "objective": "Checkout",
    "summary": "Small",
    "functions": ["Cart"],
    "requirements": [
        {
            "key": "R1",
            "module": "Cart",
            "title": "Add to cart",
            "description": "",
            "type": "Functional",
            "status": "Confirmed",
            "source": "req.txt",
        }
    ],
    "missing": [],
    "vague": [],
    "conflicts": [],
    "edge_cases": [],
    "questions": [
        {"requirement_key": "R1", "question": "Max quantity?", "reason": "Missing.", "suggested_answer": "10"}
    ],
}


@pytest.fixture
def project(client):
    return client.post("/api/projects", json={"name": "Apex Checkout"}).json()["id"]


def use_provider(monkeypatch, provider):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: provider)
    return provider


def upload(client, project_id, text=b"CHK-01 As a shopper I can add to cart"):
    client.post(f"/api/projects/{project_id}/files", files={"file": ("req.txt", text, "text/plain")})


def test_run_and_read_the_latest_analysis(client, monkeypatch, project):
    fake = use_provider(monkeypatch, FakeProvider(answer=AI_ANSWER))
    upload(client, project)
    response = client.post(f"/api/projects/{project}/analysis")
    assert response.status_code == 201
    body = response.json()
    assert body["provider"] == "fake"
    assert body["result"]["requirements"][0]["id"] == "REQ-001"
    assert body["result"]["questions"][0] == {
        "id": "Q-01",
        "req": "REQ-001",
        "question": "Max quantity?",
        "reason": "Missing.",
        "suggested_answer": "10",
    }
    assert "CHK-01" in fake.calls[0]["content"]
    assert client.get(f"/api/projects/{project}/analysis").json()["id"] == body["id"]


def test_pasted_text_only(client, monkeypatch, project):
    fake = use_provider(monkeypatch, FakeProvider(answer=AI_ANSWER))
    response = client.post(f"/api/projects/{project}/analysis", json={"pasted_text": "Login with email"})
    assert response.status_code == 201
    assert "Login with email" in fake.calls[0]["content"]


def test_no_text_is_422_and_uses_no_quota(client, monkeypatch, project):
    fake = use_provider(monkeypatch, FakeProvider(answer=AI_ANSWER))
    response = client.post(f"/api/projects/{project}/analysis")
    assert response.status_code == 422
    assert "no readable requirement text" in response.json()["detail"]
    assert fake.calls == []


@pytest.mark.parametrize(
    "error, code",
    [
        (base.AIRateLimitError("quota"), 429),
        (base.AIUnavailableError("busy"), 503),
        (base.AIBadResponseError("bad"), 502),
    ],
)
def test_ai_errors_and_nothing_saved(client, monkeypatch, project, error, code):
    use_provider(monkeypatch, FakeProvider(error=error))
    upload(client, project)
    assert client.post(f"/api/projects/{project}/analysis").status_code == code
    assert client.get(f"/api/projects/{project}/analysis").status_code == 404


def test_not_configured_is_503(client, monkeypatch, project):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    upload(client, project)
    response = client.post(f"/api/projects/{project}/analysis")
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_not_analysed_yet_is_404(client, project):
    response = client.get(f"/api/projects/{project}/analysis")
    assert response.status_code == 404
    assert "not been analysed" in response.json()["detail"]


def test_missing_project_is_404(client, monkeypatch):
    use_provider(monkeypatch, FakeProvider(answer=AI_ANSWER))
    assert client.post("/api/projects/999/analysis").status_code == 404
    assert client.get("/api/projects/999/analysis").status_code == 404
