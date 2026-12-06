"""Tests for /api/projects/{id}/scenarios. A fake provider stands in for the real AI."""

import pytest

from backend.app.agents.qa_plan import SECTIONS
from backend.app.ai import base
from backend.app.ai.fake import FakeProvider

ANALYSIS = {
    "objective": "Let customers buy items.", "summary": "Cart and payment.", "functions": ["Cart"],
    "requirements": [
        {"key": "R1", "module": "Cart", "title": "Add to cart", "description": "", "type": "Functional",
         "status": "Confirmed", "source": "", "quote": ""},
        {"key": "R2", "module": "Pay", "title": "Payment methods", "description": "", "type": "Functional",
         "status": "Needs clarification", "source": "", "quote": ""},
    ],
    "missing": [], "vague": [], "conflicts": [], "edge_cases": [],
    "questions": [{"requirement_key": "R2", "question": "Which cards?", "reason": "", "suggested_answer": ""}],
}  # fmt: skip
PLAN = {key: f"{title} text." for key, title, _ in SECTIONS}


def scenario(codes, title, type_="Positive", module="Cart"):
    return {"requirement_codes": codes, "module": module, "title": title, "description": "Works.",
            "type": type_, "priority": "High"}  # fmt: skip


SCENARIOS = {"scenarios": [
    scenario(["REQ-001"], "Verify adding one item"),
    scenario(["REQ-002"], "Verify Visa is accepted", module="Pay"),
    scenario(["REQ-002"], "Verify Amex is rejected", "Negative", "Pay"),
]}  # fmt: skip


@pytest.fixture
def ai(monkeypatch):
    """The fake AI the scenario endpoint will use. Tests change `.answer` or `.error` to control it."""
    fake = FakeProvider(answer=SCENARIOS)
    monkeypatch.setattr("backend.app.api.scenarios.get_provider", lambda **kwargs: fake)
    return fake


def approve_requirements(client, pid):
    client.post(f"/api/projects/{pid}/requirements/approval")


def approve_new_plan(client, pid):
    client.post(f"/api/projects/{pid}/test-plan")
    client.post(f"/api/projects/{pid}/test-plan/approval")


@pytest.fixture
def project(client, monkeypatch):
    """Requirements approved: ready for scenarios. The QA plan comes later, after the test cases."""
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=ANALYSIS))
    monkeypatch.setattr("backend.app.api.test_plans.get_provider", lambda **kwargs: FakeProvider(answer=PLAN))
    pid = client.post("/api/projects", json={"name": "Apex"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    client.put(f"/api/projects/{pid}/questions/Q-01/answer", json={"answer": "Visa and Mastercard"})
    approve_requirements(client, pid)
    return pid


def url(pid, path=""):
    return f"/api/projects/{pid}/scenarios{path}"


def codes(body):
    return [(s["code"], [link["code"] for link in s["requirements"]]) for s in body["scenarios"]]


def test_generate_scenarios(client, project, ai):
    response = client.post(url(project))
    assert response.status_code == 201
    body = response.json()
    assert (body["version"], body["status"], body["needs_review"]) == (1, "Draft", False)
    assert codes(body) == [("TS-001", ["REQ-001"]), ("TS-002", ["REQ-002"]), ("TS-003", ["REQ-002"])]
    assert body["scenarios"][0]["requirements"][0] == {
        "code": "REQ-001", "title": "Add to cart", "state": "ok", "current_title": "Add to cart",
    }  # fmt: skip
    assert body["uncovered"] == [] and body["warnings"] == []
    content = ai.calls[0]["content"]
    assert "REQ-002: Which cards? -> Visa and Mastercard" in content
    assert "QA plan" not in content  # the plan is written after the test cases, so it is not an input


def test_blocked_until_requirements_are_approved_but_no_plan_is_needed(client, ai, monkeypatch):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=ANALYSIS))
    monkeypatch.setattr("backend.app.api.test_plans.get_provider", lambda **kwargs: FakeProvider(answer=PLAN))
    pid = client.post("/api/projects", json={"name": "New"}).json()["id"]
    assert "Run the Requirement Analysis first" in client.post(url(pid)).json()["detail"]  # nothing to build on
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "x"})
    assert "Approve the requirements first" in client.post(url(pid)).json()["detail"]
    client.put(f"/api/projects/{pid}/questions/Q-01/answer", json={"answer": "Visa"})
    assert ai.calls == []  # no quota used while blocked
    approve_requirements(client, pid)
    assert client.post(url(pid)).status_code == 201  # no plan exists, and none is needed


@pytest.mark.parametrize("error, code", [(base.AIRateLimitError("quota"), 429), (base.AIUnavailableError("busy"), 503)])
def test_ai_errors_save_nothing(client, project, ai, error, code):
    ai.error = error
    assert client.post(url(project)).status_code == code
    assert client.get(url(project)).status_code == 404


def test_uncovered_requirement_is_listed(client, project, ai):
    ai.answer = {"scenarios": [scenario(["REQ-001"], "Verify adding one item")]}
    body = client.post(url(project)).json()
    assert body["uncovered"] == ["REQ-002"]
    assert body["warnings"] == ["REQ-002 has no scenario. Add one, or regenerate."]


def test_add_edit_and_delete_a_draft_scenario(client, project, ai):
    client.post(url(project))
    added = client.post(url(project, "/items"), json={"requirement_codes": ["req-002"], "title": "Verify refund"})
    assert added.status_code == 201
    assert codes(added.json())[-1] == ("TS-004", ["REQ-002"])

    edited = client.patch(url(project, "/items/TS-004"), json={"priority": "Low", "requirement_codes": ["REQ-001"]})
    last = edited.json()["scenarios"][-1]
    assert (last["priority"], last["requirements"][0]["code"], edited.json()["version"]) == ("Low", "REQ-001", 1)

    deleted = client.delete(url(project, "/items/TS-004"))
    assert deleted.status_code == 200 and len(deleted.json()["scenarios"]) == 3


@pytest.mark.parametrize(
    "body", [{"requirement_codes": [], "title": "X"}, {"requirement_codes": ["REQ-001"], "title": " "}]
)
def test_invalid_new_scenario_is_422(client, project, ai, body):
    client.post(url(project))
    assert client.post(url(project, "/items"), json=body).status_code == 422


def test_unknown_requirement_code_is_refused(client, project, ai):
    client.post(url(project))
    response = client.post(url(project, "/items"), json={"requirement_codes": ["REQ-404"], "title": "X"})
    assert response.status_code == 422 and "REQ-404" in response.json()["detail"]


def test_unknown_scenario_is_404_and_makes_no_new_version(client, project, ai):
    client.post(url(project))
    client.post(url(project, "/approval"))
    assert client.patch(url(project, "/items/TS-999"), json={"title": "X"}).status_code == 404
    assert [v["version"] for v in client.get(url(project, "/versions")).json()] == [1]


def test_editing_an_approved_set_keeps_it_and_makes_a_new_draft(client, project, ai):
    client.post(url(project))
    assert client.post(url(project, "/approval")).json()["status"] == "Approved"
    edited = client.patch(url(project, "/items/TS-002"), json={"title": "Verify Visa and Mastercard"}).json()
    assert (edited["version"], edited["status"], edited["provider"]) == (2, "Draft", "manual")
    assert codes(edited) == [("TS-001", ["REQ-001"]), ("TS-002", ["REQ-002"]), ("TS-003", ["REQ-002"])]
    statuses = {v["version"]: v["status"] for v in client.get(url(project, "/versions")).json()}
    assert statuses == {1: "Approved", 2: "Draft"}


def test_changed_requirement_is_flagged_then_reviewed_by_resaving_the_link(client, project, ai):
    client.post(url(project))
    client.patch(f"/api/projects/{project}/requirements/REQ-002", json={"title": "Refunds"})
    approve_requirements(client, project)

    body = client.get(url(project)).json()
    assert body["needs_review"] is True
    assert body["scenarios"][1]["requirements"][0]["state"] == "changed"
    assert 'TS-002 covers REQ-002, which changed from "Payment methods" to "Refunds".' in body["review_reasons"]
    blocked = client.post(url(project, "/approval"))
    assert blocked.status_code == 409 and "need review" in blocked.json()["detail"]

    not_yet = client.post(url(project, "/review"))
    assert not_yet.status_code == 409 and "Review the links to REQ-002 first" in not_yet.json()["detail"]
    for code in ("TS-002", "TS-003"):  # the QA engineer checks each scenario and saves its link again
        client.patch(url(project, f"/items/{code}"), json={"requirement_codes": ["REQ-002"]})
    reviewed = client.get(url(project)).json()  # saving every changed link is the review
    assert (reviewed["needs_review"], reviewed["review_reasons"]) == (False, [])
    assert client.post(url(project, "/approval")).status_code == 200


def test_reviewing_an_approved_set_makes_a_new_draft(client, project, ai):
    client.post(url(project))
    client.post(url(project, "/approval"))
    client.post(f"/api/projects/{project}/requirements", json={"title": "Refunds"})  # a new requirement
    approve_requirements(client, project)
    reviewed = client.post(url(project, "/review")).json()
    assert (reviewed["version"], reviewed["status"], reviewed["needs_review"]) == (2, "Draft", False)


def test_review_is_refused_when_nothing_changed(client, project, ai):
    client.post(url(project))
    client.post(url(project, "/approval"))
    response = client.post(url(project, "/review"))
    assert response.status_code == 409 and "Nothing to review" in response.json()["detail"]
    current = client.get(url(project)).json()
    assert (current["version"], current["status"]) == (1, "Approved")  # the approval is untouched


def test_deleted_requirement_is_flagged_as_missing(client, project, ai):
    client.post(url(project))
    client.delete(f"/api/projects/{project}/requirements/REQ-001")
    body = client.get(url(project)).json()
    assert body["scenarios"][0]["requirements"][0]["state"] == "missing"
    assert "TS-001 covers REQ-001, which no longer exists." in body["review_reasons"]


def test_a_new_plan_does_not_make_scenarios_need_review(client, project, ai):
    client.post(url(project))
    approve_new_plan(client, project)  # the plan comes after the scenarios, so it never changes them
    body = client.get(url(project)).json()
    assert (body["needs_review"], body["review_reasons"]) == (False, [])


def test_approve_and_not_twice(client, project, ai):
    client.post(url(project))
    approved = client.post(url(project, "/approval")).json()
    assert approved["status"] == "Approved" and approved["approved_at"] is not None
    again = client.post(url(project, "/approval"))
    assert again.status_code == 409 and "already approved" in again.json()["detail"]


def test_missing_set_and_project_are_404(client, project):
    assert client.get(url(project)).status_code == 404
    assert client.get(url(999)).status_code == 404
    assert client.post(url(999, "/approval")).status_code == 404


def test_approving_the_requirements_again_without_changes_does_not_flag_scenarios(client, project, ai):
    client.post(url(project))
    client.delete(f"/api/projects/{project}/requirements/approval")
    approve_requirements(client, project)
    body = client.get(url(project)).json()
    assert (body["needs_review"], body["review_reasons"]) == (False, [])
    assert client.post(url(project, "/approval")).status_code == 200


def test_a_changed_description_flags_only_the_scenarios_that_cover_it(client, project, ai):
    client.post(url(project))
    client.patch(f"/api/projects/{project}/requirements/REQ-002", json={"description": "Visa only"})
    approve_requirements(client, project)
    body = client.get(url(project)).json()
    assert [s["requirements"][0]["state"] for s in body["scenarios"]] == ["ok", "changed", "changed"]
    assert [r for r in body["review_reasons"] if "REQ-" in r] == [
        "TS-002 covers REQ-002, which changed.",
        "TS-003 covers REQ-002, which changed.",
    ]
    for code in ("TS-002", "TS-003"):
        client.patch(url(project, f"/items/{code}"), json={"requirement_codes": ["REQ-002"]})
    assert client.get(url(project)).json()["needs_review"] is False


def test_a_new_requirement_is_reported_and_cleared_by_review(client, project, ai):
    client.post(url(project))
    client.post(f"/api/projects/{project}/requirements", json={"title": "Refunds"})
    approve_requirements(client, project)
    body = client.get(url(project)).json()
    assert "REQ-003 was added after these scenarios were made." in body["review_reasons"]
    assert client.post(url(project, "/review")).json()["needs_review"] is False
