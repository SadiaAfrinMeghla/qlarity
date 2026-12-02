"""Tests for /api/projects/{id}/test-cases. A fake provider stands in for the real AI."""

import pytest
from sqlmodel import select

from backend.app.ai import base
from backend.app.ai.fake import FakeProvider
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.models.test_case import TestCase

from .test_scenarios_api import ANALYSIS, PLAN, SCENARIOS


def case(scenario_code, title):
    return {"scenario_code": scenario_code, "title": title, "preconditions": "Cart is empty", "test_data": "",
            "steps": ["Open the cart", "Add one item"], "expected_result": "One item is shown",
            "priority": "High", "automation": "Yes"}  # fmt: skip


CASES = {"test_cases": [
    case("TS-001", "Verify one item is added"),
    case("TS-002", "Verify a Visa card is accepted"),
    case("TS-003", "Verify an Amex card is rejected"),
]}  # fmt: skip
NEW_CASE = {"scenario_code": "TS-001", "title": "Verify ten items", "steps": "1. Add ten items",
            "expected_result": "Ten items are shown"}  # fmt: skip
PASSED = {"status": "Passed", "actual_result": "As expected"}


@pytest.fixture
def ai(monkeypatch):
    """The fake AI the test case endpoint will use. Tests change `.answer` or `.error` to control it."""
    fake = FakeProvider(answer=CASES)
    monkeypatch.setattr("backend.app.api.test_cases.get_provider", lambda **kwargs: fake)
    return fake


@pytest.fixture
def project(client, monkeypatch):
    """Requirements, QA plan and scenarios all approved: ready for test cases."""
    for module, answer in (("analysis", ANALYSIS), ("test_plans", PLAN), ("scenarios", SCENARIOS)):
        monkeypatch.setattr(f"backend.app.api.{module}.get_provider", lambda answer=answer, **kw: FakeProvider(answer))
    pid = client.post("/api/projects", json={"name": "Apex"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    client.put(f"/api/projects/{pid}/questions/Q-01/answer", json={"answer": "Visa and Mastercard"})
    client.post(f"/api/projects/{pid}/requirements/approval")
    client.post(f"/api/projects/{pid}/test-plan")
    client.post(f"/api/projects/{pid}/test-plan/approval")
    client.post(f"/api/projects/{pid}/scenarios")
    assert client.post(f"/api/projects/{pid}/scenarios/approval").status_code == 200
    return pid


def url(pid, path=""):
    return f"/api/projects/{pid}/test-cases{path}"


def generate_and_approve(client, pid):
    client.post(url(pid))
    assert client.post(url(pid, "/approval")).status_code == 200


def rename_scenario(client, pid, code, title):
    """Edit a scenario and approve the scenarios again, as a person would."""
    client.patch(f"/api/projects/{pid}/scenarios/items/{code}", json={"title": title})
    assert client.post(f"/api/projects/{pid}/scenarios/approval").status_code == 200


def test_generate_test_cases(client, project, ai):
    response = client.post(url(project))
    assert response.status_code == 201
    body = response.json()
    assert (body["version"], body["status"], body["needs_review"], body["uncovered"]) == (1, "Draft", False, [])
    assert [(c["code"], c["scenario"]["code"]) for c in body["test_cases"]] == [
        ("TC-001", "TS-001"), ("TC-002", "TS-002"), ("TC-003", "TS-003"),
    ]  # fmt: skip
    first = body["test_cases"][0]
    assert first["steps"] == "1. Open the cart\n2. Add one item"
    assert first["requirement_codes"] == ["REQ-001"]
    assert first["scenario"] == {
        "code": "TS-001", "title": "Verify adding one item", "requirement_codes": ["REQ-001"], "state": "ok",
        "current_title": "Verify adding one item", "current_requirement_codes": ["REQ-001"],
    }  # fmt: skip
    assert first["execution_status"] == "Not tested"
    assert body["results"]["Not tested"] == 3 and body["results"]["Passed"] == 0


def test_the_ai_gets_the_scenarios_answers_and_plan(client, project, ai):
    client.post(url(project))
    content = ai.calls[0]["content"]
    assert "- TS-002 [Pay, Positive, High; covers REQ-002] Verify Visa is accepted" in content
    assert "- REQ-002: Which cards? -> Visa and Mastercard" in content
    assert "## Test Environment\nTest Environment text." in content
    assert "## Scope of Testing" not in content  # only the sections the agent needs


def test_generate_needs_approved_scenarios(client, project, ai):
    client.patch(f"/api/projects/{project}/scenarios/items/TS-001", json={"title": "Changed"})  # a new draft
    response = client.post(url(project))
    assert response.status_code == 409
    assert "Approve the test scenarios first" in response.json()["detail"]
    assert ai.calls == []


def test_generate_needs_up_to_date_scenarios(client, project, ai):
    client.post(f"/api/projects/{project}/test-plan")  # a new plan: the approved scenarios now need review
    client.post(f"/api/projects/{project}/test-plan/approval")
    response = client.post(url(project))
    assert response.status_code == 409
    assert "need review" in response.json()["detail"]


def test_ai_failure_saves_nothing(client, project, ai):
    ai.error = base.AIRateLimitError("The Gemini free daily quota is used up.")
    assert client.post(url(project)).status_code == 429
    assert client.get(url(project, "/versions")).json() == []
    assert client.get(url(project)).status_code == 404


def test_coverage_warning_for_a_scenario_without_cases(client, project, ai):
    ai.answer = {"test_cases": CASES["test_cases"][:2]}
    body = client.post(url(project)).json()
    assert body["warnings"] == ["TS-003 has no test case. Add one, or regenerate."]
    assert body["uncovered"] == ["TS-003"]


def test_add_edit_and_delete_a_draft_case_in_place(client, project, ai):
    client.post(url(project))
    response = client.post(url(project, "/items"), json=NEW_CASE)
    assert response.status_code == 201
    added = response.json()["test_cases"][-1]
    assert (added["code"], added["requirement_codes"], added["automation"]) == ("TC-004", ["REQ-001"], "No")
    body = client.patch(url(project, "/items/tc-004"), json={"priority": "Low", "title": None}).json()
    assert body["test_cases"][-1]["priority"] == "Low"
    assert body["test_cases"][-1]["title"] == "Verify ten items"  # null means "no change"
    body = client.delete(url(project, "/items/TC-004")).json()
    assert [c["code"] for c in body["test_cases"]] == ["TC-001", "TC-002", "TC-003"]
    assert body["version"] == 1


@pytest.mark.parametrize(
    "data, status",
    [
        ({**NEW_CASE, "scenario_code": "TS-404"}, 422),
        ({**NEW_CASE, "steps": "  "}, 422),
        ({**NEW_CASE, "expected_result": ""}, 422),
        ({**NEW_CASE, "automation": "Maybe"}, 422),
    ],
)
def test_invalid_cases_are_refused(client, project, ai, data, status):
    client.post(url(project))
    response = client.post(url(project, "/items"), json=data)
    assert response.status_code == status
    if data["scenario_code"] == "TS-404":
        assert response.json()["detail"] == "Unknown scenario: TS-404."


def test_unknown_case_is_404(client, project, ai):
    client.post(url(project))
    assert client.patch(url(project, "/items/TC-999"), json={"title": "x"}).status_code == 404
    assert client.delete(url(project, "/items/TC-999")).status_code == 404
    assert client.put(url(project, "/items/TC-999/result"), json=PASSED).status_code == 404


def test_editing_an_approved_set_saves_a_new_draft(client, project, ai):
    generate_and_approve(client, project)
    body = client.patch(url(project, "/items/TC-001"), json={"title": "Verify one item, again"}).json()
    assert (body["version"], body["status"], body["provider"]) == (2, "Draft", "manual")
    versions = client.get(url(project, "/versions")).json()
    assert [(v["version"], v["status"]) for v in versions] == [(2, "Draft"), (1, "Approved")]


def test_recording_a_result_keeps_the_version_and_the_approval(client, project, ai):
    generate_and_approve(client, project)
    response = client.put(url(project, "/items/TC-002/result"), json={**PASSED, "bug_ticket": "JIRA-12"})
    assert response.status_code == 200
    body = response.json()
    assert (body["version"], body["status"]) == (1, "Approved")
    second = body["test_cases"][1]
    assert (second["execution_status"], second["actual_result"], second["bug_ticket"]) == ("Passed", "As expected",
                                                                                           "JIRA-12")  # fmt: skip
    assert second["executed_at"] is not None
    assert body["results"]["Passed"] == 1 and body["results"]["Not tested"] == 2


def test_resetting_a_result_to_not_tested_clears_its_time(client, project, ai):
    client.post(url(project))
    client.put(url(project, "/items/TC-001/result"), json={"status": "Failed", "bug_ticket": "JIRA-7"})
    body = client.put(url(project, "/items/TC-001/result"), json={"status": "Not tested"}).json()
    first = body["test_cases"][0]
    assert (first["execution_status"], first["bug_ticket"], first["executed_at"]) == ("Not tested", "", None)


def test_results_are_carried_into_a_new_version(client, project, ai):
    generate_and_approve(client, project)
    client.put(url(project, "/items/TC-003/result"), json={"status": "Failed", "bug_ticket": "JIRA-9"})
    body = client.patch(url(project, "/items/TC-001"), json={"priority": "Low"}).json()
    assert body["version"] == 2
    assert (body["test_cases"][2]["execution_status"], body["test_cases"][2]["bug_ticket"]) == ("Failed", "JIRA-9")


def test_a_bad_result_status_is_refused(client, project, ai):
    client.post(url(project))
    assert client.put(url(project, "/items/TC-001/result"), json={"status": "Done"}).status_code == 422


def test_approve(client, project, ai):
    client.post(url(project))
    body = client.post(url(project, "/approval")).json()
    assert body["status"] == "Approved" and body["approved_at"]
    again = client.post(url(project, "/approval"))
    assert again.status_code == 409
    assert again.json()["detail"] == "Test cases v1 are already approved."


def test_approve_needs_cases(client, project, ai):
    client.post(url(project))
    for code in ("TC-001", "TC-002", "TC-003"):
        client.delete(url(project, f"/items/{code}"))
    response = client.post(url(project, "/approval"))
    assert response.status_code == 409
    assert response.json()["detail"] == "There are no test cases to approve."


def test_changed_scenario_needs_review(client, project, ai):
    generate_and_approve(client, project)
    rename_scenario(client, project, "TS-002", "Verify Visa and Mastercard are accepted")
    body = client.get(url(project)).json()
    assert body["needs_review"] is True
    assert body["review_reasons"] == [
        "The test scenarios changed after these test cases were made.",
        'TC-002 tests TS-002, which changed: title "Verify Visa is accepted" is now '
        '"Verify Visa and Mastercard are accepted".',
    ]
    link = body["test_cases"][1]["scenario"]
    assert (link["state"], link["current_title"]) == ("changed", "Verify Visa and Mastercard are accepted")


def test_changed_scenario_requirements_are_named(client, project, ai):
    generate_and_approve(client, project)
    client.patch(f"/api/projects/{project}/scenarios/items/TS-001", json={"requirement_codes": ["REQ-001", "REQ-002"]})
    client.post(f"/api/projects/{project}/scenarios/approval")
    reasons = client.get(url(project)).json()["review_reasons"]
    assert "TC-001 tests TS-001, which changed: requirements REQ-001 are now REQ-001, REQ-002." in reasons


def test_deleted_scenario_is_reported(client, project, ai):
    generate_and_approve(client, project)
    client.delete(f"/api/projects/{project}/scenarios/items/TS-003")
    client.post(f"/api/projects/{project}/scenarios/approval")
    body = client.get(url(project)).json()
    assert "TC-003 tests TS-003, which no longer exists." in body["review_reasons"]
    assert body["test_cases"][2]["scenario"]["state"] == "missing"


def test_review_flow(client, project, ai):
    generate_and_approve(client, project)
    rename_scenario(client, project, "TS-002", "Verify Visa and Mastercard are accepted")
    assert client.post(url(project, "/approval")).status_code == 409  # needs review first

    refused = client.post(url(project, "/review"))
    assert refused.status_code == 409
    assert "Review the links to TS-002 first" in refused.json()["detail"]

    resaved = client.patch(url(project, "/items/TC-002"), json={"scenario_code": "TS-002"}).json()
    assert resaved["test_cases"][1]["scenario"]["state"] == "ok"
    assert resaved["test_cases"][1]["scenario"]["title"] == "Verify Visa and Mastercard are accepted"

    body = client.post(url(project, "/review")).json()
    assert (body["version"], body["status"], body["needs_review"], body["review_reasons"]) == (2, "Draft", False, [])
    assert client.post(url(project, "/approval")).json()["status"] == "Approved"


def test_review_is_refused_when_nothing_changed(client, project, ai):
    generate_and_approve(client, project)
    response = client.post(url(project, "/review"))
    assert response.status_code == 409
    assert response.json()["detail"].startswith("Nothing to review")
    assert [v["version"] for v in client.get(url(project, "/versions")).json()] == [1]


def test_review_needs_the_scenarios_approved_again(client, project, ai):
    generate_and_approve(client, project)
    client.patch(f"/api/projects/{project}/scenarios/items/TS-002", json={"title": "Changed"})  # draft, not approved
    response = client.post(url(project, "/review"))
    assert response.status_code == 409
    assert "Approve the test scenarios first" in response.json()["detail"]


def test_project_without_test_cases(client, project):
    assert client.get(url(project, "/versions")).json() == []
    response = client.get(url(project))
    assert response.status_code == 404
    assert response.json()["detail"] == "This project has no test cases yet."


def test_unknown_project_is_404(client):
    assert client.get(url(999)).status_code == 404
    assert client.post(url(999)).status_code == 404


def test_deleting_the_project_deletes_its_test_cases(client, project, ai):
    client.post(url(project))
    assert client.delete(f"/api/projects/{project}").status_code == 204
    assert client.get(url(project)).status_code == 404


def test_gates_are_checked_before_the_ai_is_loaded(client, project, monkeypatch):
    def no_ai(**kwargs):
        raise base.AINotConfiguredError("No AI is set up.")

    monkeypatch.setattr("backend.app.api.test_cases.get_provider", no_ai)
    client.patch(f"/api/projects/{project}/scenarios/items/TS-001", json={"title": "Changed"})
    response = client.post(url(project))
    assert response.status_code == 409
    assert "Approve the test scenarios first" in response.json()["detail"]


def test_cases_are_listed_in_number_order_past_999(client, project, ai):
    client.post(url(project))
    session = next(app.dependency_overrides[get_session]())  # the test database, to fake a very large project
    rows = session.exec(select(TestCase).order_by(TestCase.id)).all()
    for row, code in zip(rows, ("TC-998", "TC-999", "TC-1000"), strict=True):
        row.code = code
        session.add(row)
    session.commit()
    body = client.post(url(project, "/items"), json=NEW_CASE).json()
    assert [c["code"] for c in body["test_cases"]] == ["TC-998", "TC-999", "TC-1000", "TC-1001"]
    recorded = client.put(url(project, "/items/TC-1001/result"), json=PASSED).json()
    assert recorded["test_cases"][-1]["execution_status"] == "Passed"
