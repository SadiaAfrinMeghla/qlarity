"""AI endpoints: /api/ai. Check the settings and test the connection."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..ai import base
from ..ai.factory import get_provider
from ..core.config import get_ai_settings

router = APIRouter(prefix="/api/ai", tags=["AI"])

ERROR_CODES = {
    base.AINotConfiguredError: status.HTTP_503_SERVICE_UNAVAILABLE,
    base.AIAuthError: status.HTTP_502_BAD_GATEWAY,
    base.AIRateLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
    base.AIUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    base.AIBadResponseError: status.HTTP_502_BAD_GATEWAY,
}

TEST_TIMEOUT_SECONDS = 30  # a "hello" call should answer in seconds; agents keep the longer limit
TEST_INSTRUCTIONS = "You are a connection test. Answer with the JSON requested and nothing else."
TEST_CONTENT = 'Set "status" to "ok" and "reply" to a short greeting for a QA engineer.'
TEST_SCHEMA = {
    "type": "object",
    "properties": {"status": {"type": "string"}, "reply": {"type": "string"}},
    "required": ["status", "reply"],
}


class AIStatus(BaseModel):
    provider: str
    model: str
    key_set: bool  # only whether a key exists, never the key itself


class AITestResult(BaseModel):
    provider: str
    reply: str


def ai_error(error: base.AIError) -> HTTPException:
    """Turn an AI error into an HTTP error. The message is already safe to show."""
    return HTTPException(ERROR_CODES.get(type(error), status.HTTP_502_BAD_GATEWAY), detail=str(error))


@router.get("/status", response_model=AIStatus, summary="Show the AI settings (no call to the AI)")
def ai_status():
    settings = get_ai_settings()
    return AIStatus(provider=settings.provider, model=settings.gemini_model, key_set=bool(settings.gemini_api_key))


@router.post(
    "/test",
    response_model=AITestResult,
    summary="Make one small real call to the AI",
    responses={
        429: {"description": "Quota used up"},
        502: {"description": "AI rejected the key or gave a bad answer"},
        503: {"description": "AI not configured or unreachable"},
    },
)
def ai_test():
    """Uses one request from your quota. Use it to check the key and model work."""
    try:
        provider = get_provider(timeout=TEST_TIMEOUT_SECONDS)
        answer = provider.generate_json(TEST_INSTRUCTIONS, TEST_CONTENT, TEST_SCHEMA)
    except base.AIError as error:
        raise ai_error(error)
    return AITestResult(provider=provider.name, reply=str(answer.get("reply", "")))
