"""Tests for the Gemini adapter. No real network calls: a fake transport answers instead."""

import json

import httpx
import pytest

from backend.app.ai import base
from backend.app.ai.factory import get_provider
from backend.app.ai.gemini import GeminiProvider

KEY = "test-key-123"
SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}


def gemini(handler, waits=None):
    """A Gemini provider whose network and sleep are fake. Pass a list as `waits` to record the pauses."""
    record = waits if waits is not None else []
    return GeminiProvider(KEY, "test-model", transport=httpx.MockTransport(handler), sleep=record.append)


def answer(payload, status=200):
    return lambda request: httpx.Response(status, json=payload)


def text_answer(text):
    return answer({"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_sends_the_right_request():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"summary": "ok"}'}]}}]})

    assert gemini(handler).generate_json("Be brief.", "Requirements text", SCHEMA) == {"summary": "ok"}
    assert seen["url"].endswith("/models/test-model:generateContent")
    assert KEY not in seen["url"]  # the key is never in the URL
    assert seen["headers"]["x-goog-api-key"] == KEY
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "Be brief."
    assert seen["body"]["contents"][0]["parts"][0]["text"] == "Requirements text"
    assert seen["body"]["generationConfig"]["responseFormat"]["text"]["schema"] == SCHEMA
    assert seen["body"]["generationConfig"]["responseFormat"]["text"]["mimeType"] == "APPLICATION_JSON"


def test_thinking_parts_are_skipped():
    parts = [{"text": "let me think", "thought": True}, {"text": '{"summary": "ok"}'}]
    provider = gemini(answer({"candidates": [{"content": {"parts": parts}}]}))
    assert provider.generate_json("x", "y", SCHEMA) == {"summary": "ok"}


@pytest.mark.parametrize(
    "status, payload, error",
    [
        (400, {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}, base.AIAuthError),
        (403, {"error": {}}, base.AIAuthError),
        (404, {"error": {}}, base.AINotConfiguredError),
        (429, {"error": {}}, base.AIRateLimitError),
        (503, {"error": {}}, base.AIUnavailableError),
        (400, {"error": {"details": [{"reason": "INVALID_ARGUMENT"}]}}, base.AIBadResponseError),
    ],
)
def test_http_errors_become_friendly_errors(status, payload, error):
    with pytest.raises(error) as caught:
        gemini(answer(payload, status)).generate_json("x", "y", SCHEMA)
    assert KEY not in str(caught.value)  # the key never appears in a message


@pytest.mark.parametrize("text", ["not json", "[1, 2]", ""])
def test_unusable_answers_are_bad_response(text):
    with pytest.raises(base.AIBadResponseError):
        gemini(text_answer(text)).generate_json("x", "y", SCHEMA)


def test_missing_candidates_is_bad_response():
    with pytest.raises(base.AIBadResponseError):
        gemini(answer({"promptFeedback": {"blockReason": "SAFETY"}})).generate_json("x", "y", SCHEMA)


def test_network_failure_is_unavailable():
    def handler(request):
        raise httpx.ConnectError("no network")

    with pytest.raises(base.AIUnavailableError, match="Cannot reach Gemini"):
        gemini(handler).generate_json("x", "y", SCHEMA)


def test_timeout_is_unavailable():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(base.AIUnavailableError, match="too long"):
        gemini(handler).generate_json("x", "y", SCHEMA)


@pytest.mark.parametrize("key, model, message", [("", "m", "GEMINI_API_KEY"), ("k", "", "GEMINI_MODEL")])
def test_missing_settings_are_reported(key, model, message):
    with pytest.raises(base.AINotConfiguredError, match=message):
        GeminiProvider(key, model)


def test_factory_builds_gemini_from_settings(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    provider = get_provider()
    assert isinstance(provider, GeminiProvider) and provider.model == "test-model"


def test_factory_rejects_unknown_provider(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "chatgpt")
    with pytest.raises(base.AINotConfiguredError, match="Unknown AI provider"):
        get_provider()


def test_bad_request_shows_googles_reason_without_the_key():
    payload = {"error": {"message": f'Unknown name "responseFormat". Key {KEY} was used.'}}
    with pytest.raises(base.AIBadResponseError) as caught:
        gemini(answer(payload, 400)).generate_json("x", "y", SCHEMA)
    message = str(caught.value)
    assert 'Unknown name "responseFormat"' in message
    assert KEY not in message and "[hidden]" in message


def sequence(*responses):
    """A handler that gives each response in turn: an int is a status code, an exception is raised."""
    queue = list(responses)

    def handler(request):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, int):
            return httpx.Response(item, json={"error": {}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": item}]}}]})

    return handler


def test_busy_then_success_is_retried():
    waits = []
    provider = gemini(sequence(503, 503, '{"summary": "ok"}'), waits)
    assert provider.generate_json("x", "y", SCHEMA) == {"summary": "ok"}
    assert waits == [2, 5]


def test_dropped_connection_then_success_is_retried():
    waits = []
    provider = gemini(sequence(httpx.ConnectError("dropped"), '{"summary": "ok"}'), waits)
    assert provider.generate_json("x", "y", SCHEMA) == {"summary": "ok"}
    assert waits == [2]


def test_timeout_is_not_retried():
    waits = []
    with pytest.raises(base.AIUnavailableError, match="too long"):
        gemini(sequence(httpx.ReadTimeout("slow"), '{"summary": "ok"}'), waits).generate_json("x", "y", SCHEMA)
    assert waits == []


def test_gives_up_after_three_busy_answers():
    waits = []
    with pytest.raises(base.AIUnavailableError, match="busy"):
        gemini(sequence(503, 503, 503), waits).generate_json("x", "y", SCHEMA)
    assert waits == [2, 5]


@pytest.mark.parametrize("status", [429, 400, 403, 404])
def test_errors_that_will_not_fix_themselves_are_not_retried(status):
    waits = []
    with pytest.raises(base.AIError):
        gemini(sequence(status), waits).generate_json("x", "y", SCHEMA)
    assert waits == []


def test_factory_passes_a_shorter_timeout(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    assert get_provider(timeout=30)._timeout == 30
    assert get_provider()._timeout == 120


def test_cut_off_answer_says_so():
    payload = {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": '{"summary": "ha'}]}}]}
    with pytest.raises(base.AIBadResponseError, match="too long"):
        gemini(answer(payload)).generate_json("x", "y", SCHEMA)


@pytest.mark.parametrize(
    "payload",
    [
        {"promptFeedback": {"blockReason": "SAFETY"}},
        {"candidates": [{"finishReason": "RECITATION", "content": {"parts": []}}]},
    ],
)
def test_blocked_answer_says_so(payload):
    with pytest.raises(base.AIBadResponseError, match="refused to answer"):
        gemini(answer(payload)).generate_json("x", "y", SCHEMA)


def test_normal_finish_reason_is_fine():
    payload = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"summary": "ok"}'}]}}]}
    assert gemini(answer(payload)).generate_json("x", "y", SCHEMA) == {"summary": "ok"}


def quota_error(quota_id, delay=None):
    details = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": quota_id}]}]
    if delay is not None:
        details.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay})
    return {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": details}}


@pytest.mark.parametrize(
    "payload, retry_after, message",
    [
        (quota_error("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "37s"), 37.0, "per-minute"),
        (quota_error("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "12.5s"), 12.5, "per-minute"),
        (quota_error("GenerateRequestsPerDayPerProjectPerModel-FreeTier", "37s"), None, "daily quota"),
        (quota_error("GenerateRequestsPerMinutePerProjectPerModel-FreeTier"), None, "used up for now"),
        ({"error": {}}, None, "used up for now"),
    ],
)
def test_rate_limit_says_whether_waiting_helps(payload, retry_after, message):
    with pytest.raises(base.AIRateLimitError, match=message) as caught:
        gemini(answer(payload, 429)).generate_json("x", "y", SCHEMA)
    assert caught.value.retry_after == retry_after
