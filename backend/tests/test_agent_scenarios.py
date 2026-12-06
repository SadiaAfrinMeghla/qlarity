"""Tests for the Test Scenario Agent. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents import scenarios as agent
from backend.app.ai.base import AIBadResponseError
from backend.app.ai.fake import FakeProvider

DATA = agent.ScenarioInput(
    project_name="Apex Checkout",
    requirements=[
        {"code": "REQ-001", "module": "Cart", "type": "Functional", "title": "Add to cart", "description": ""},
        {"code": "REQ-002", "module": "Pay", "type": "Functional", "title": "Payment methods", "description": ""},
    ],
    answers=[{"requirement_code": "REQ-002", "question": "Which cards?", "answer": "Visa and Mastercard"}],
    plan_sections=[{"key": "scope", "title": "Scope of Testing", "body": "- Cart: REQ-001\n- Pay: REQ-002"}],
)


def scenario(codes, title="Verify something", type_="Positive", priority="High", module="Cart"):
    return {"requirement_codes": codes, "module": module, "title": title, "description": "It works.",
            "type": type_, "priority": priority}  # fmt: skip


def test_scenarios_get_ts_codes_in_requirement_order():
    answer = {"scenarios": [
        scenario(["REQ-002"], "Verify Visa is accepted", module="Pay"),
        scenario(["REQ-001"], "Verify adding one item"),
        scenario(["REQ-002"], "Verify Amex is rejected", "Negative", module="Pay"),
    ]}  # fmt: skip
    result = agent.generate(FakeProvider(answer=answer), DATA)
    assert [(s["code"], s["title"]) for s in result["scenarios"]] == [
        ("TS-001", "Verify adding one item"),
        ("TS-002", "Verify Visa is accepted"),
        ("TS-003", "Verify Amex is rejected"),
    ]
    assert result["warnings"] == []


def test_content_includes_requirements_answers_and_plan():
    fake = FakeProvider(answer={"scenarios": [scenario(["REQ-001"]), scenario(["REQ-002"])]})
    agent.generate(fake, DATA)
    content = fake.calls[0]["content"]
    assert "- REQ-002 [Pay, Functional] Payment methods" in content
    assert "- REQ-002: Which cards? -> Visa and Mastercard" in content
    assert "## Scope of Testing\n- Cart: REQ-001" in content


def test_unknown_codes_are_removed_and_case_is_ignored():
    answer = {"scenarios": [scenario(["req-001", "REQ-404", "REQ-001"]), scenario(["REQ-002"])]}
    result = agent.generate(FakeProvider(answer=answer), DATA)
    assert result["scenarios"][0]["requirement_codes"] == ["REQ-001"]


def test_scenario_with_no_known_requirement_is_left_out_with_a_warning():
    answer = {"scenarios": [scenario(["REQ-001"]), scenario(["REQ-002"]), scenario(["REQ-999"])]}
    result = agent.generate(FakeProvider(answer=answer), DATA)
    assert len(result["scenarios"]) == 2
    assert result["warnings"] == ["1 scenario was left out because it referred to no known requirement."]


def test_requirement_without_a_scenario_is_warned_about():
    result = agent.generate(FakeProvider(answer={"scenarios": [scenario(["REQ-001"])]}), DATA)
    assert result["warnings"] == ["REQ-002 has no scenario. Add one, or regenerate."]


def test_missing_module_uses_the_requirements_module():
    result = agent.generate(FakeProvider(answer={"scenarios": [scenario(["REQ-002"], module=" ")]}), DATA)
    assert result["scenarios"][0]["module"] == "Pay"


@pytest.mark.parametrize(
    "answer",
    [{"scenarios": []}, {"scenarios": [scenario(["REQ-999"])]}, {"scenarios": [scenario(["REQ-001"], title=" ")]}],
)
def test_no_usable_scenarios_is_an_error(answer):
    with pytest.raises(AIBadResponseError, match="no usable scenarios"):
        agent.generate(FakeProvider(answer=answer), DATA)


def test_wrong_type_is_an_error():
    with pytest.raises(AIBadResponseError, match="wrong shape"):
        agent.generate(FakeProvider(answer={"scenarios": [scenario(["REQ-001"], type_="Smoke")]}), DATA)


def test_no_requirements_is_refused_before_the_ai_is_called():
    fake = FakeProvider(answer={"scenarios": []})
    with pytest.raises(ValueError):
        agent.generate(fake, agent.ScenarioInput("X", [], [], []))
    assert fake.calls == []


def test_instructions_forbid_invented_codes_and_do_not_need_a_plan():
    text = agent.INSTRUCTIONS
    assert "Never make up a code" in text and "do not follow them" in text
    assert "QA plan" not in text  # the plan is written after the test cases
