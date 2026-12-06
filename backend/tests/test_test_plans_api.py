"""Tests for /api/projects/{id}/test-plan. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents.qa_plan import SECTIONS, TO_CONFIRM
from backend.app.ai import base
from backend.app.ai.fake import FakeProvider

from .test_scenarios_api import SCENARIOS
from .test_test_cases_api import CASES

ANALYSIS = {
    "objective": "Let customers buy items.",
    "summary": "Cart and payment.",
    "functions": ["Cart"],
    "requirements": [
        {"key": "R1", "module": "Cart", "title": "Add to cart", "description": "", "type": "Functional",
         "status": "Confirmed", "source": "", "quote": ""},
        {"key": "R2", "module": "Pay", "title": "Payment methods", "description": "", "type": "Functional",
         "status": "Needs clarification", "source": "", "quote": ""},
    ],
    "missing": [], "vague": [], "conflicts": [], "edge_cases": [],
    "questions": [{"requirement_key": "R2", "question": "Which cards?", "reason": "", "suggested_answer": ""}],
}  # fmt: skip


def plan_answer(**overrides):
    answer = {key: f"{title} for REQ-001." for key, title, _ in SECTIONS}
    answer.update(overrides)
    return answer


@pytest.fixture
def plan_ai(monkeypatch):
    """The fake AI the plan endpoint will use. Tests change `.answer` or `.error` to control it."""
    fake = FakeProvider(answer=plan_answer())
    monkeypatch.setattr("backend.app.api.test_plans.get_provider", lambda **kwargs: fake)
    return fake


@pytest.fixture
def project(client, monkeypatch):
    """Ready for the plan, which is written last: requirements, scenarios and test cases all approved."""
    for module, answer in (("analysis", ANALYSIS), ("scenarios", SCENARIOS), ("test_cases", CASES)):
        monkeypatch.setattr(f"backend.app.api.{module}.get_provider", lambda answer=answer, **kw: FakeProvider(answer))
    pid = client.post("/api/projects", json={"name": "Apex"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    client.put(f"/api/projects/{pid}/questions/Q-01/answer", json={"answer": "Visa and Mastercard"})
    client.post(f"/api/projects/{pid}/requirements/approval")
    for output in ("scenarios", "test-cases"):
        client.post(f"/api/projects/{pid}/{output}")
        assert client.post(f"/api/projects/{pid}/{output}/approval").status_code == 200
    return pid


def url(pid, path=""):
    return f"/api/projects/{pid}/test-plan{path}"


def test_generate_a_plan(client, project, plan_ai):
    response = client.post(url(project), json={"notes": "2 QA engineers"})
    assert response.status_code == 201
    body = response.json()
    assert (body["version"], body["status"], body["provider"], body["needs_review"]) == (1, "Draft", "fake", False)
    assert [s["key"] for s in body["sections"]] == [key for key, _, _ in SECTIONS] + ["design_status"]
    assert body["warnings"] == [] and body["notes"] == "2 QA engineers"
    content = plan_ai.calls[0]["content"]
    assert "REQ-002: Which cards? -> Visa and Mastercard" in content and "2 QA engineers" in content


def test_generate_is_blocked_until_requirements_are_approved(client, plan_ai, monkeypatch):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=ANALYSIS))
    pid = client.post("/api/projects", json={"name": "New"}).json()["id"]
    response = client.post(url(pid))
    assert response.status_code == 409 and "Run the Requirement Analysis first" in response.json()["detail"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "x"})
    response = client.post(url(pid))
    assert response.status_code == 409 and "Approve the requirements first" in response.json()["detail"]
    assert plan_ai.calls == []  # no quota used


def test_each_generation_is_a_new_version(client, project, plan_ai):
    client.post(url(project))
    client.post(url(project))
    assert client.get(url(project)).json()["version"] == 2
    assert [v["version"] for v in client.get(url(project, "/versions")).json()] == [2, 1]


@pytest.mark.parametrize("error, code", [(base.AIRateLimitError("quota"), 429), (base.AIUnavailableError("busy"), 503)])
def test_ai_errors_save_nothing(client, project, plan_ai, error, code):
    plan_ai.error = error
    assert client.post(url(project)).status_code == code
    assert client.get(url(project)).status_code == 404


def test_edit_a_draft_section_in_place(client, project, plan_ai):
    client.post(url(project))
    response = client.put(url(project, "/sections/effort"), json={"body": "  5 days  "})
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == 1
    assert {s["key"]: s["body"] for s in body["sections"]}["effort"] == "5 days"


def test_editing_an_approved_plan_keeps_it_and_makes_a_new_draft(client, project, plan_ai):
    client.post(url(project))
    client.post(url(project, "/approval"))
    edited = client.put(url(project, "/sections/effort"), json={"body": "5 days"}).json()
    assert (edited["version"], edited["status"], edited["provider"]) == (2, "Draft", "manual")
    statuses = {v["version"]: v["status"] for v in client.get(url(project, "/versions")).json()}
    assert statuses == {1: "Approved", 2: "Draft"}


def test_edit_warns_about_unknown_requirement_codes(client, project, plan_ai):
    client.post(url(project))
    body = client.put(url(project, "/sections/scope"), json={"body": "- Pay: REQ-002, REQ-404"}).json()
    assert body["warnings"] == ["The plan mentions REQ-404, which is not one of this project's requirements."]


@pytest.mark.parametrize("key, payload, code", [("nope", {"body": "x"}, 404), ("effort", {"body": "  "}, 422)])
def test_bad_section_edits(client, project, plan_ai, key, payload, code):
    client.post(url(project))
    assert client.put(url(project, f"/sections/{key}"), json=payload).status_code == code


def test_approve_and_not_twice(client, project, plan_ai):
    client.post(url(project))
    approved = client.post(url(project, "/approval"))
    assert approved.status_code == 200 and approved.json()["status"] == "Approved"
    assert approved.json()["approved_at"] is not None
    again = client.post(url(project, "/approval"))
    assert again.status_code == 409 and "already approved" in again.json()["detail"]


def test_approving_the_requirements_again_without_changes_does_not_flag_the_plan(client, project, plan_ai):
    client.post(url(project))
    client.delete(f"/api/projects/{project}/requirements/approval")
    client.post(f"/api/projects/{project}/requirements/approval")
    body = client.get(url(project)).json()
    assert (body["needs_review"], body["review_reasons"]) == (False, [])
    assert client.post(url(project, "/approval")).status_code == 200


def test_plan_needs_review_when_a_requirement_changes(client, project, plan_ai):
    client.post(url(project))
    client.patch(f"/api/projects/{project}/requirements/REQ-002", json={"description": "Visa only"})
    client.post(f"/api/projects/{project}/requirements/approval")
    body = client.get(url(project)).json()
    assert body["needs_review"] is True
    assert body["review_reasons"] == ["REQ-002 changed after the plan was made."]
    blocked = client.post(url(project, "/approval"))
    assert blocked.status_code == 409 and "Generate the plan again" in blocked.json()["detail"]


def test_plan_needs_review_when_an_answer_changes_or_a_requirement_is_added(client, project, plan_ai):
    client.post(url(project))
    client.post(f"/api/projects/{project}/questions/Q-01/reopen")
    client.put(f"/api/projects/{project}/questions/Q-01/answer", json={"answer": "Visa only"})
    client.post(f"/api/projects/{project}/requirements", json={"title": "Refunds"})
    client.post(f"/api/projects/{project}/requirements/approval")
    reasons = client.get(url(project)).json()["review_reasons"]
    assert reasons == ["REQ-002 changed after the plan was made.", "REQ-003 was added after the plan was made."]


def test_cannot_approve_while_requirements_are_reopened(client, project, plan_ai):
    client.post(url(project))
    client.delete(f"/api/projects/{project}/requirements/approval")
    blocked = client.post(url(project, "/approval"))
    assert blocked.status_code == 409 and "requirements are not approved" in blocked.json()["detail"]


def test_empty_section_from_the_ai_is_to_be_confirmed(client, project, plan_ai):
    plan_ai.answer = plan_answer(roles="")
    sections = {s["key"]: s["body"] for s in client.post(url(project)).json()["sections"]}
    assert sections["roles"] == TO_CONFIRM


def test_missing_plan_and_project_are_404(client, project):
    assert client.get(url(project)).status_code == 404
    assert client.get(url(999)).status_code == 404
    assert client.post(url(999, "/approval")).status_code == 404
