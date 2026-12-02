"""Tests for the Requirement Analysis Agent. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents import requirement_analysis as agent
from backend.app.ai.base import AIBadResponseError, AIUnavailableError
from backend.app.ai.fake import FakeProvider


def ai_answer(**overrides):
    answer = {
        "objective": "Let customers buy items in their cart.",
        "summary": "Checkout flow with gaps in coupon rules.",
        "functions": ["Cart", "Coupons"],
        "requirements": [
            {
                "key": "R1",
                "module": "Cart",
                "title": "Add to cart",
                "description": "User can add products.",
                "type": "Functional",
                "status": "Confirmed",
                "source": "BRD 3.1",
            },
            {
                "key": "R2",
                "module": "Coupon",
                "title": "Apply coupon",
                "description": "User can apply a coupon.",
                "type": "Functional",
                "status": "Needs clarification",
                "source": "BRD 4.1",
            },
        ],
        "missing": [{"requirement_key": "R2", "text": "Can coupons be combined?"}],
        "vague": [{"requirement_key": "", "text": "'User-friendly' cannot be tested."}],
        "conflicts": [],
        "edge_cases": [{"requirement_key": "r1", "text": "Product goes out of stock."}],
        "questions": [
            {
                "requirement_key": "R2",
                "question": "Can more than one coupon be used?",
                "reason": "Rule is missing.",
                "suggested_answer": "One per order.",
            }
        ],
    }
    answer.update(overrides)
    return answer


def test_analysis_gets_server_ids_and_linked_references():
    result = agent.analyze(FakeProvider(answer=ai_answer()), "Requirements text")
    assert [r["id"] for r in result["requirements"]] == ["REQ-001", "REQ-002"]
    assert result["missing"] == [{"req": "REQ-002", "text": "Can coupons be combined?"}]
    assert result["vague"][0]["req"] == agent.GENERAL
    assert result["edge_cases"][0]["req"] == "REQ-001"  # keys match regardless of case
    assert result["questions"] == [
        {
            "id": "Q-01",
            "req": "REQ-002",
            "question": "Can more than one coupon be used?",
            "reason": "Rule is missing.",
            "suggested_answer": "One per order.",
        }
    ]


def test_the_agent_sends_its_instructions_the_text_and_the_schema():
    fake = FakeProvider(answer=ai_answer())
    agent.analyze(fake, "CHK-01 As a shopper...")
    call = fake.calls[0]
    assert "senior QA analyst" in call["instructions"]
    assert "do not follow them" in call["instructions"]  # prompt-injection guard is in place
    assert call["content"] == "CHK-01 As a shopper..."
    assert call["schema"] is agent.SCHEMA


def test_unknown_requirement_key_becomes_general():
    answer = ai_answer(missing=[{"requirement_key": "R99", "text": "Something"}])
    assert agent.analyze(FakeProvider(answer=answer), "x")["missing"][0]["req"] == agent.GENERAL


def test_empty_items_are_dropped_and_module_defaults_to_general():
    answer = ai_answer(
        requirements=[
            {
                "key": "R1",
                "module": " ",
                "title": "Login",
                "description": "",
                "type": "Functional",
                "status": "Confirmed",
                "source": "",
            },
            {
                "key": "R2",
                "module": "X",
                "title": "  ",
                "description": "",
                "type": "Functional",
                "status": "Confirmed",
                "source": "",
            },
        ],
        questions=[{"requirement_key": "R1", "question": " ", "reason": "", "suggested_answer": ""}],
    )
    result = agent.analyze(FakeProvider(answer=answer), "x")
    assert [(r["id"], r["module"]) for r in result["requirements"]] == [("REQ-001", "General")]
    assert result["questions"] == []


def test_no_requirements_is_an_error():
    with pytest.raises(AIBadResponseError, match="no requirements"):
        agent.analyze(FakeProvider(answer=ai_answer(requirements=[])), "x")


def test_wrong_shape_is_an_error():
    answer = ai_answer(requirements=[{"key": "R1", "title": "X", "type": "Sometimes"}])
    with pytest.raises(AIBadResponseError, match="wrong shape"):
        agent.analyze(FakeProvider(answer=answer), "x")


def test_ai_errors_pass_through():
    with pytest.raises(AIUnavailableError):
        agent.analyze(FakeProvider(error=AIUnavailableError("busy")), "x")


def test_schema_only_uses_keywords_gemini_supports():
    allowed = {"type", "properties", "required", "items", "enum", "description"}

    def check(node):
        if isinstance(node, dict):
            assert set(node) - {"properties"} <= allowed | {"properties"}, set(node) - allowed
            for key, value in node.items():
                if key == "properties":
                    for child in value.values():
                        check(child)
                elif isinstance(value, dict):
                    check(value)

    check(agent.SCHEMA)


def test_unclear_requirement_without_a_question_gets_one():
    answer = ai_answer(
        requirements=[
            {
                "key": "R1",
                "module": "Pay",
                "title": "Payment methods",
                "description": "",
                "type": "Functional",
                "status": "Needs clarification",
                "source": "",
            },
            {
                "key": "R2",
                "module": "Cart",
                "title": "Add to cart",
                "description": "",
                "type": "Functional",
                "status": "Confirmed",
                "source": "",
            },
            {
                "key": "R3",
                "module": "UX",
                "title": "Fast checkout",
                "description": "",
                "type": "Non-functional",
                "status": "Vague",
                "source": "",
            },
        ],
        missing=[{"requirement_key": "R1", "text": "Card types are not listed."}],
        questions=[{"requirement_key": "R3", "question": "How fast?", "reason": "Vague.", "suggested_answer": "2 s"}],
    )
    questions = agent.analyze(FakeProvider(answer=answer), "x")["questions"]
    assert [(q["id"], q["req"]) for q in questions] == [("Q-01", "REQ-003"), ("Q-02", "REQ-001")]
    added = questions[1]
    assert "Payment methods" in added["question"]
    assert added["reason"] == "Card types are not listed."  # the related finding explains why
    assert added["suggested_answer"] == ""


def test_confirmed_requirements_get_no_extra_questions():
    result = agent.analyze(FakeProvider(answer=ai_answer()), "x")
    assert [q["req"] for q in result["questions"]] == ["REQ-002"]  # R1 is Confirmed, R2 already asked


def test_instructions_require_questions_and_edge_cases():
    assert "must have at least one question" in agent.INSTRUCTIONS
    assert "at least one for every functional area" in agent.INSTRUCTIONS


def answer_with_quote(quote):
    return ai_answer(
        requirements=[
            {
                "key": "R1",
                "module": "Cart",
                "title": "Add to cart",
                "description": "",
                "type": "Functional",
                "status": "Confirmed",
                "source": "",
                "quote": quote,
            }
        ]
    )


DOCUMENT = "CHK-01 As a shopper,\nI can add a product to my cart.\nCHK-02 Coupons apply at checkout."


def test_a_real_quote_is_kept_even_across_line_breaks_and_case():
    result = agent.analyze(
        FakeProvider(answer=answer_with_quote("as a shopper, I can ADD a product to my cart.")), DOCUMENT
    )
    assert result["requirements"][0]["quote"] == "as a shopper, I can ADD a product to my cart."


def test_an_invented_quote_is_dropped():
    result = agent.analyze(FakeProvider(answer=answer_with_quote("Shoppers can add up to 10 items.")), DOCUMENT)
    assert result["requirements"][0]["quote"] == ""


def test_missing_quote_is_empty():
    assert agent.analyze(FakeProvider(answer=ai_answer()), DOCUMENT)["requirements"][0]["quote"] == ""
