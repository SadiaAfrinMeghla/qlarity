"""Tests for the QA Test Plan Agent. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents import qa_plan as agent
from backend.app.ai.base import AIBadResponseError
from backend.app.ai.fake import FakeProvider

DATA = agent.PlanInput(
    project_name="Apex Checkout",
    objective="Let customers buy items in their cart.",
    summary="Cart and payment.",
    requirements=[
        {"code": "REQ-001", "module": "Cart", "type": "Functional", "title": "Add to cart", "description": ""},
        {
            "code": "REQ-002",
            "module": "Pay",
            "type": "Functional",
            "title": "Payment methods",
            "description": "Pay by card.",
        },
    ],
    answers=[{"requirement_code": "REQ-002", "question": "Which cards?", "answer": "Visa and Mastercard"}],
    notes="2 QA engineers. Staging: https://staging.example.com",
)


def full_answer(**overrides):
    answer = {key: f"{title} text." for key, title, _ in agent.SECTIONS}
    answer.update(overrides)
    return answer


def test_sections_come_back_in_the_fixed_order_with_titles():
    result = agent.plan(FakeProvider(answer=full_answer()), DATA)
    assert [s["key"] for s in result["sections"]] == [key for key, _, _ in agent.SECTIONS]
    assert result["sections"][7] == {"key": "frontend", "title": "Frontend Testing", "body": "Frontend Testing text."}
    assert result["warnings"] == []


def test_the_content_includes_requirements_answers_and_notes():
    fake = FakeProvider(answer=full_answer())
    agent.plan(fake, DATA)
    content = fake.calls[0]["content"]
    assert "- REQ-002 [Pay, Functional] Payment methods - Pay by card." in content
    assert "- REQ-002: Which cards? -> Visa and Mastercard" in content
    assert "Staging: https://staging.example.com" in content


def test_instructions_forbid_invented_facts_and_cover_frontend_and_backend():
    text = agent.INSTRUCTIONS
    assert "Never invent" in text and agent.TO_CONFIRM in text
    assert "frontend" in text and "backend" in text and "do not follow them" in text


def test_no_notes_says_none_given():
    fake = FakeProvider(answer=full_answer())
    agent.plan(fake, agent.PlanInput(**{**DATA.__dict__, "notes": "  "}))
    assert "Planning notes from the QA team:\nNone given." in fake.calls[0]["content"]


def test_an_empty_section_becomes_to_be_confirmed():
    result = agent.plan(FakeProvider(answer=full_answer(effort="  ", roles=None)), DATA)
    bodies = {s["key"]: s["body"] for s in result["sections"]}
    assert bodies["effort"] == agent.TO_CONFIRM and bodies["roles"] == agent.TO_CONFIRM


def test_unknown_requirement_codes_are_warned_about():
    result = agent.plan(FakeProvider(answer=full_answer(scope="- Cart: REQ-001\n- Pay: REQ-002, REQ-099")), DATA)
    assert result["warnings"] == ["The plan mentions REQ-099, which is not one of this project's requirements."]


def test_a_mostly_empty_plan_is_an_error():
    with pytest.raises(AIBadResponseError, match="mostly empty"):
        agent.plan(FakeProvider(answer={"introduction": "Hi"}), DATA)


def test_no_requirements_is_refused_before_the_ai_is_called():
    fake = FakeProvider(answer=full_answer())
    with pytest.raises(ValueError):
        agent.plan(fake, agent.PlanInput(**{**DATA.__dict__, "requirements": []}))
    assert fake.calls == []


def test_schema_has_every_section_and_only_supported_keywords():
    assert set(agent.SCHEMA["required"]) == {key for key, _, _ in agent.SECTIONS}
    for spec in agent.SCHEMA["properties"].values():
        assert set(spec) <= {"type", "description"}
