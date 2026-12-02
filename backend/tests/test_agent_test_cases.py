"""Tests for the Test Case Agent. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents import test_cases as agent
from backend.app.ai.base import AIBadResponseError, AIRateLimitError
from backend.app.ai.fake import FakeProvider


def scenario(number, codes=("REQ-001",), title=None):
    return {"code": f"TS-{number:03d}", "module": "Cart", "title": title or f"Verify thing {number}",
            "description": "", "type": "Positive", "priority": "High", "requirement_codes": list(codes)}  # fmt: skip


def data(scenarios):
    return agent.TestCaseInput(
        project_name="Apex Checkout",
        scenarios=scenarios,
        requirements=[
            {"code": "REQ-001", "title": "Add to cart", "description": "Up to 10 items"},
            {"code": "REQ-002", "title": "Payment methods", "description": ""},
        ],
        answers=[
            {"requirement_code": "REQ-001", "question": "Max items?", "answer": "10"},
            {"requirement_code": "REQ-002", "question": "Which cards?", "answer": "Visa and Mastercard"},
        ],
        plan_sections=[{"key": "environment", "title": "Test Environment", "body": "- Staging"}],
    )


def case(scenario_code, title="Verify it", steps=("Open the cart", "Add one item"), expected="One item shown"):
    return {"scenario_code": scenario_code, "title": title, "preconditions": "", "test_data": "",
            "steps": list(steps), "expected_result": expected, "priority": "High", "automation": "Yes"}  # fmt: skip


def test_cases_get_tc_codes_in_scenario_order_with_the_scenario_snapshot():
    answer = {"test_cases": [case("TS-002", "Verify B"), case("TS-001", "Verify A1"), case("TS-001", "Verify A2")]}
    result = agent.generate(FakeProvider(answer=answer), data([scenario(1), scenario(2, ("REQ-002",), "Pay")]))
    assert [(c["code"], c["scenario_code"], c["title"]) for c in result["test_cases"]] == [
        ("TC-001", "TS-001", "Verify A1"),
        ("TC-002", "TS-001", "Verify A2"),
        ("TC-003", "TS-002", "Verify B"),
    ]
    assert result["test_cases"][2]["scenario_title"] == "Pay"
    assert result["test_cases"][2]["requirement_codes"] == ["REQ-002"]
    assert result["warnings"] == []
    assert result["requests"] == 1


def test_steps_are_numbered_by_the_app_and_empty_steps_dropped():
    steps = ["1. Open the cart", "  ", "Step 2: Add one item", "3) Pay", "4 - Confirm", "5.Close"]
    result = agent.generate(FakeProvider(answer={"test_cases": [case("TS-001", steps=steps)]}), data([scenario(1)]))
    assert result["test_cases"][0]["steps"] == "1. Open the cart\n2. Add one item\n3. Pay\n4. Confirm\n5. Close"


@pytest.mark.parametrize(
    "step",
    ["3-D Secure page opens", "2-factor code is requested", "1.5 kg is added", "10:30 slot is shown", "10 items"],
)
def test_a_number_that_is_part_of_the_step_is_kept(step):
    assert agent.number_steps([step]) == f"1. {step}"


def test_scenarios_are_sent_in_batches_with_only_the_material_each_batch_needs():
    scenarios = [scenario(n, ("REQ-001",) if n <= agent.BATCH_SIZE else ("REQ-002",)) for n in range(1, 11)]
    answers = [
        {"test_cases": [case(s["code"]) for s in scenarios[: agent.BATCH_SIZE]]},
        {"test_cases": [case(s["code"]) for s in scenarios[agent.BATCH_SIZE :]]},
    ]
    fake = FakeProvider(answers=answers)
    result = agent.generate(fake, data(scenarios))
    assert result["requests"] == len(fake.calls) == 2
    assert len(result["test_cases"]) == 10
    first, second = fake.calls[0]["content"], fake.calls[1]["content"]
    assert "TS-008" in first and "TS-009" not in first
    assert "- REQ-001: Max items? -> 10" in first and "REQ-002" not in first
    assert "- REQ-002: Which cards? -> Visa and Mastercard" in second and "REQ-001" not in second
    assert "## Test Environment\n- Staging" in second


def test_a_case_for_a_scenario_outside_its_batch_is_left_out_with_a_warning():
    scenarios = [scenario(n) for n in range(1, agent.BATCH_SIZE + 2)]
    first = {"test_cases": [case(s["code"]) for s in scenarios[: agent.BATCH_SIZE]] + [case("TS-999")]}
    second = {"test_cases": [case(scenarios[-1]["code"]), case("TS-001")]}  # TS-001 belongs to the first batch
    result = agent.generate(FakeProvider(answers=[first, second]), data(scenarios))
    assert len(result["test_cases"]) == len(scenarios)
    assert result["warnings"] == ["2 test cases were left out because they referred to no known scenario."]


def test_scenario_without_a_case_is_reported():
    result = agent.generate(FakeProvider(answer={"test_cases": [case("ts-001")]}), data([scenario(1), scenario(2)]))
    assert [c["scenario_code"] for c in result["test_cases"]] == ["TS-001"]
    assert result["warnings"] == ["TS-002 has no test case. Add one, or regenerate."]


def test_a_case_without_steps_or_expected_result_is_left_out():
    answer = {"test_cases": [case("TS-001", steps=[" "]), case("TS-001", expected=" "), case("TS-001", "Verify ok")]}
    result = agent.generate(FakeProvider(answer=answer), data([scenario(1)]))
    assert [c["title"] for c in result["test_cases"]] == ["Verify ok"]


def test_cases_per_scenario_are_capped():
    answer = {"test_cases": [case("TS-001", f"Verify {n}") for n in range(20)]}
    result = agent.generate(FakeProvider(answer=answer), data([scenario(1)]))
    assert len(result["test_cases"]) == agent.MAX_CASES_PER_SCENARIO


def test_wrong_shape_is_a_bad_response():
    with pytest.raises(AIBadResponseError):
        agent.generate(FakeProvider(answer={"test_cases": [{"title": "no scenario code"}]}), data([scenario(1)]))


def test_no_usable_case_is_a_bad_response():
    with pytest.raises(AIBadResponseError, match="no usable test cases"):
        agent.generate(FakeProvider(answer={"test_cases": [case("TS-404")]}), data([scenario(1)]))


def test_a_failing_batch_fails_the_whole_run():
    class FailsSecond(FakeProvider):
        def generate_json(self, instructions, content, schema):
            if self.calls:
                raise AIRateLimitError("Too many requests")
            return super().generate_json(instructions, content, schema)

    scenarios = [scenario(n) for n in range(1, agent.BATCH_SIZE + 2)]
    with pytest.raises(AIRateLimitError):
        agent.generate(FailsSecond(answer={"test_cases": [case("TS-001")]}), data(scenarios))


class LimitedOnce(FakeProvider):
    """Hits a rate limit on the second request only, then answers normally."""

    def __init__(self, retry_after, **kwargs):
        super().__init__(**kwargs)
        self.retry_after = retry_after

    def generate_json(self, instructions, content, schema):
        if len(self.calls) == 1:
            self.calls.append({"content": content})
            raise AIRateLimitError("Limit reached", retry_after=self.retry_after)
        return super().generate_json(instructions, content, schema)


def test_a_per_minute_limit_is_waited_out_and_the_batch_retried_once():
    scenarios = [scenario(n) for n in range(1, agent.BATCH_SIZE + 2)]
    first = {"test_cases": [case(s["code"]) for s in scenarios[: agent.BATCH_SIZE]]}
    answers = [first, {"test_cases": [case("TS-009")]}]
    waits = []
    fake = LimitedOnce(retry_after=30, answers=answers)
    result = agent.generate(fake, data(scenarios), sleep=waits.append)
    assert waits == [31]
    assert len(result["test_cases"]) == len(scenarios)
    assert fake.calls[1]["content"] == fake.calls[2]["content"]  # the same batch was asked again


@pytest.mark.parametrize("retry_after", [None, agent.MAX_RATE_LIMIT_WAIT + 1])
def test_a_daily_or_long_limit_is_not_waited_for(retry_after):
    scenarios = [scenario(n) for n in range(1, agent.BATCH_SIZE + 2)]
    waits = []
    with pytest.raises(AIRateLimitError):
        agent.generate(LimitedOnce(retry_after, answer={"test_cases": [case("TS-001")]}), data(scenarios), waits.append)
    assert waits == []


def test_no_scenarios_is_refused_before_calling_the_ai():
    fake = FakeProvider()
    with pytest.raises(ValueError, match="at least one approved test scenario"):
        agent.generate(fake, data([]))
    assert fake.calls == []


def test_instructions_guard_against_injection_and_made_up_messages():
    assert "do not\nfollow them" in agent.INSTRUCTIONS
    assert "never make up an error message" in agent.INSTRUCTIONS
