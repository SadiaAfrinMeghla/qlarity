"""Gemini adapter: calls Google's Gemini REST API and returns JSON."""

import json
import re
import time
from collections.abc import Callable
from typing import Any

import httpx

from .base import (
    AIAuthError,
    AIBadResponseError,
    AINotConfiguredError,
    AIProvider,
    AIRateLimitError,
    AIUnavailableError,
)

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 120
RETRY_WAITS = (2, 5)  # seconds to wait before each retry of a temporary failure
BLOCKED_REASONS = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}
RETRY_STATUS = {500, 502, 503, 504}  # Google is busy or briefly broken; 429 (quota) is not retried


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        timeout: float = TIMEOUT_SECONDS,
    ):
        if not api_key:
            raise AINotConfiguredError("No Gemini API key is set. Add GEMINI_API_KEY to the .env file.")
        if not model:
            raise AINotConfiguredError("No Gemini model is set. Add GEMINI_MODEL to the .env file.")
        self._api_key = api_key
        self.model = model
        self._transport = transport  # tests pass a fake transport; real use leaves it empty
        self._sleep = sleep  # tests pass a fake sleep so they do not really wait
        self._timeout = timeout  # seconds to wait for one answer

    def generate_json(self, instructions: str, content: str, schema: dict[str, Any]) -> dict[str, Any]:
        body = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {
                "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}},
            },
        }
        # The key goes in a header, never in the URL, so it cannot leak into logs or error messages.
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        response = self._post_with_retries(body, headers)
        self._raise_for_status(response)
        return self._parse(response)

    def _post_with_retries(self, body: dict[str, Any], headers: dict[str, str]) -> httpx.Response:
        """Send the request. Temporary failures (Google busy, connection dropped) are retried."""
        for attempt in range(len(RETRY_WAITS) + 1):
            last_try = attempt == len(RETRY_WAITS)
            try:
                with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                    response = client.post(API_URL.format(model=self.model), json=body, headers=headers)
            except httpx.TimeoutException:  # not retried: three slow tries would keep you waiting 6 minutes
                raise AIUnavailableError("Gemini took too long to answer. Try again.") from None
            except httpx.HTTPError:
                if last_try:
                    raise AIUnavailableError("Cannot reach Gemini. Check your internet connection.") from None
            else:
                if response.status_code not in RETRY_STATUS or last_try:
                    return response
            self._sleep(RETRY_WAITS[attempt])
        raise AssertionError("unreachable")

    def _raise_for_status(self, response: httpx.Response) -> None:
        code = response.status_code
        if code < 400:
            return
        reason = _google_reason(response)
        if code in (401, 403) or "API_KEY" in reason:
            raise AIAuthError("Gemini rejected the API key. Check GEMINI_API_KEY in the .env file.")
        if code == 404:
            raise AINotConfiguredError(
                f'Gemini has no model called "{self.model}". Check GEMINI_MODEL in the .env file.'
            )
        if code == 429:
            raise _rate_limit_error(response)
        if code >= 500:
            raise AIUnavailableError("Gemini is busy or having problems right now. Try again in a few minutes.")
        detail = self._safe_message(response)
        raise AIBadResponseError(f"Gemini refused the request (error {code}){': ' + detail if detail else '.'}")

    def _safe_message(self, response: httpx.Response) -> str:
        """Google's own error text, shortened, with the key removed in case it ever appears."""
        try:
            message = str(response.json()["error"].get("message", ""))
        except (ValueError, KeyError, TypeError, AttributeError):
            return ""
        return message.replace(self._api_key, "[hidden]")[:300]

    @staticmethod
    def _parse(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            raise AIBadResponseError("Gemini gave an answer that could not be read. Try again.") from None
        _check_finished(data)
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            result = json.loads(text)
        except (ValueError, KeyError, IndexError, TypeError):
            raise AIBadResponseError("Gemini gave an answer that could not be read. Try again.") from None
        if not isinstance(result, dict):
            raise AIBadResponseError("Gemini gave an answer in the wrong shape. Try again.")
        return result


def _check_finished(data: Any) -> None:
    """Explain a cut-off or blocked answer instead of calling it unreadable."""
    if not isinstance(data, dict):
        return
    blocked = (data.get("promptFeedback") or {}).get("blockReason")
    candidates = data.get("candidates") or [{}]
    finish = candidates[0].get("finishReason", "") if isinstance(candidates[0], dict) else ""
    if finish == "MAX_TOKENS":
        raise AIBadResponseError(
            "The answer was too long for the AI and got cut off. Analyse fewer or shorter files at a time."
        )
    if blocked or finish in BLOCKED_REASONS:
        raise AIBadResponseError(
            f"Gemini refused to answer this content ({blocked or finish}). Check the text, or try a different model."
        )


def _rate_limit_error(response: httpx.Response) -> AIRateLimitError:
    """Tell a per-minute limit (worth waiting for) from a daily quota (not worth waiting for)."""
    try:
        details = response.json()["error"].get("details", [])
        quota_ids = [str(v.get("quotaId", "")) for d in details for v in d.get("violations", []) if isinstance(v, dict)]
        delay = next((str(d["retryDelay"]) for d in details if "retryDelay" in d), "")
    except (ValueError, KeyError, TypeError, AttributeError):
        quota_ids, delay = [], ""
    if any("PerDay" in quota_id for quota_id in quota_ids):
        return AIRateLimitError("The Gemini free daily quota is used up. Try again tomorrow, or use another model.")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)s", delay)
    if not match:
        return AIRateLimitError("The Gemini free quota is used up for now. Wait a minute, or try again tomorrow.")
    return AIRateLimitError(
        "Gemini's per-minute request limit was reached. Wait a minute and try again.",
        retry_after=float(match.group(1)),
    )


def _google_reason(response: httpx.Response) -> str:
    """Google's short error reason, such as API_KEY_INVALID. Never the request itself."""
    try:
        details = response.json()["error"].get("details", [])
        return " ".join(str(d.get("reason", "")) for d in details)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""
