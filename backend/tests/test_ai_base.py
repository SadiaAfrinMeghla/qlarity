"""Tests for the AI provider contract and the fake provider."""

import pytest

from backend.app.ai.base import AIError, AIProvider, AIRateLimitError
from backend.app.ai.fake import FakeProvider

SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}}


def test_a_provider_must_implement_generate_json():
    class Incomplete(AIProvider):
        pass

    with pytest.raises(TypeError):
        Incomplete()


def test_fake_provider_returns_its_answer_and_records_the_call():
    fake = FakeProvider(answer={"summary": "ok"})
    assert fake.generate_json("Be brief.", "Some requirements", SCHEMA) == {"summary": "ok"}
    assert fake.calls == [{"instructions": "Be brief.", "content": "Some requirements", "schema": SCHEMA}]


def test_fake_provider_can_simulate_an_error():
    fake = FakeProvider(error=AIRateLimitError("The free quota is used up. Try again later."))
    with pytest.raises(AIError, match="free quota"):
        fake.generate_json("x", "y", SCHEMA)
