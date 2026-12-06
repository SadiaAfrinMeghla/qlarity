"""Tests for flexible and guided mode (chunk 14 step 2): warnings you can accept, locks, and what stays blocked."""

import pytest
from sqlmodel import select

from backend.app.ai.fake import FakeProvider
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.models.scenario import ScenarioSet

from .test_scenarios_api import ANALYSIS, PLAN, SCENARIOS
from .test_test_cases_api import CASES


@pytest.fixture
def ais(monkeypatch):
    """One fake AI per agent, so tests can see what each was asked."""
    fakes = {
        "analysis": FakeProvider(answer=ANALYSIS),
        "test_plans": FakeProvider(answer=PLAN),
        "scenarios": FakeProvider(answer=SCENARIOS),
        "test_cases": FakeProvider(answer=CASES),
    }
    for module, fake in fakes.items():
        monkeypatch.setattr(f"backend.app.api.{module}.get_provider", lambda fake=fake, **kw: fake)
    return fakes


def make_project(client, mode="flexible", analysed=True, approved=False):
    pid = client.post("/api/projects", json={"name": f"P-{mode}-{analysed}-{approved}", "workflow_mode": mode}).json()[
        "id"
    ]
    if analysed:
        client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
        client.put(f"/api/projects/{pid}/questions/Q-01/answer", json={"answer": "Visa"})
    if approved:
        client.post(f"/api/projects/{pid}/requirements/approval")
    return pid


def api(pid, path):
    return f"/api/projects/{pid}/{path}"


def accept(path):
    return path + "?accept_warnings=true"


# ---- flexible: warn, then go on if accepted ----


def test_a_plan_from_unapproved_requirements_needs_the_warning_accepted(client, ais):
    pid = make_project(client)
    refused = client.post(api(pid, "test-plan"))
    body = refused.json()
    assert refused.status_code == 409 and body["can_accept"] is True
    assert body["detail"] == " ".join(body["warnings"]) and "Approve the requirements first" in body["detail"]
    assert ais["test_plans"].calls == []  # no AI quota used

    made = client.post(accept(api(pid, "test-plan")))
    assert made.status_code == 201
    assert made.json()["built_from"][0]["approved"] is False  # recorded: built from unapproved requirements


def test_a_plan_can_be_approved_on_unapproved_requirements_when_accepted(client, ais):
    pid = make_project(client)
    client.post(accept(api(pid, "test-plan")))
    refused = client.post(api(pid, "test-plan/approval"))
    assert refused.status_code == 409 and refused.json()["can_accept"] is True
    assert client.post(accept(api(pid, "test-plan/approval"))).json()["status"] == "Approved"


def test_scenarios_need_no_plan(client, ais):
    pid = make_project(client, approved=True)
    made = client.post(api(pid, "scenarios"))  # nothing to accept: the plan comes after the test cases
    assert made.status_code == 201
    body = made.json()
    assert [e["type"] for e in body["built_from"]] == ["requirements"]  # no plan to record
    assert body["needs_review"] is False
    assert "## Scope" not in ais["scenarios"].calls[0]["content"]  # the AI was given no plan text
    session = next(app.dependency_overrides[get_session]())
    assert session.exec(select(ScenarioSet)).one().plan_id is None


def test_a_plan_added_later_does_not_flag_scenarios_made_without_one(client, ais):
    pid = make_project(client, approved=True)
    client.post(accept(api(pid, "scenarios")))
    client.post(api(pid, "test-plan"))
    scenarios = client.get(api(pid, "scenarios")).json()
    assert scenarios["needs_review"] is False and scenarios["review_reasons"] == []


def test_a_plan_from_draft_test_cases_uses_estimates_and_records_the_draft(client, ais):
    pid = make_project(client, approved=True)
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    client.post(api(pid, "test-cases"))  # a draft
    plan = client.post(api(pid, "test-plan"))  # nothing to accept: the plan does not wait for test cases
    assert plan.status_code == 201
    built_from = plan.json()["built_from"]
    assert [(e["type"], e["approved"]) for e in built_from] == [("requirements", True), ("test_cases", False)]
    status = next(s for s in plan.json()["sections"] if s["key"] == "design_status")["body"]
    assert "| General | 2 | - | - | Estimate (test cases not approved yet) |" in status
    assert "[ESTIMATE, test cases not approved yet]" in ais["test_plans"].calls[0]["content"]


def test_test_cases_from_draft_scenarios_need_the_warning_accepted(client, ais):
    pid = make_project(client, approved=True)
    client.post(api(pid, "scenarios"))
    refused = client.post(api(pid, "test-cases"))
    assert refused.status_code == 409 and refused.json()["can_accept"] is True
    assert "Approve the test scenarios first" in refused.json()["detail"]
    assert ais["test_cases"].calls == []

    made = client.post(accept(api(pid, "test-cases")))
    assert made.status_code == 201
    assert [(e["type"], e["approved"]) for e in made.json()["built_from"]][0] == ("scenarios", False)


def test_the_plan_needs_no_test_cases(client, ais):
    pid = make_project(client, approved=True)  # requirements approved, nothing else yet
    plan = client.post(api(pid, "test-plan"))
    assert plan.status_code == 201  # plan v1, written early
    sent = ais["test_plans"].calls[0]["content"]
    assert "[ESTIMATE, test cases not designed yet]: 2 requirements (REQ-001, REQ-002)" in sent
    assert client.post(api(pid, "test-plan/approval")).status_code == 200  # and it can be approved


# ---- what is never a warning ----


def test_no_requirements_blocks_in_both_modes_even_when_accepted(client, ais):
    for mode in ("flexible", "guided"):
        pid = make_project(client, mode, analysed=False)
        for path in ("test-plan", "scenarios"):
            response = client.post(accept(api(pid, path)))
            assert response.status_code == 409 and response.json()["can_accept"] is False
            assert "Run the Requirement Analysis first" in response.json()["detail"]


def test_no_scenarios_blocks_test_cases_even_when_accepted(client, ais):
    pid = make_project(client, approved=True)
    response = client.post(accept(api(pid, "test-cases")))
    assert response.status_code == 409 and response.json()["can_accept"] is False
    assert "no test scenarios yet" in response.json()["detail"]
    assert ais["test_cases"].calls == []


def test_a_set_that_needs_review_still_cannot_be_approved(client, ais):
    pid = make_project(client, approved=True)
    client.post(api(pid, "scenarios"))
    client.patch(api(pid, "requirements/REQ-001"), json={"title": "Add items to the basket"})  # changes a linked title
    response = client.post(accept(api(pid, "scenarios/approval")))
    assert response.status_code == 409 and "need review" in response.json()["detail"]


# ---- guided: locks ----


def test_guided_mode_blocks_and_accepting_changes_nothing(client, ais):
    pid = make_project(client, "guided")
    for path in ("test-plan", accept(api(pid, "test-plan"))[len(f"/api/projects/{pid}/") :]):
        response = client.post(api(pid, path))
        assert response.status_code == 409 and response.json()["can_accept"] is False
        assert response.json()["warnings"] == []
        assert "Approve the requirements first" in response.json()["detail"]
    assert ais["test_plans"].calls == []


def test_guided_mode_reports_the_first_problem_only(client, ais):
    pid = make_project(client, "guided")  # requirements unapproved and no test cases
    detail = client.post(api(pid, "scenarios")).json()["detail"]
    assert detail == "Approve the requirements first."


def test_guided_mode_works_when_everything_is_approved(client, ais):
    pid = make_project(client, "guided", approved=True)
    assert client.post(api(pid, "scenarios")).status_code == 201
    assert client.post(api(pid, "scenarios/approval")).status_code == 200
    assert client.post(api(pid, "test-cases")).status_code == 201
    assert client.post(api(pid, "test-cases/approval")).status_code == 200
    assert client.post(api(pid, "test-plan")).status_code == 201  # last
    assert client.post(api(pid, "test-plan/approval")).status_code == 200


def test_guided_mode_allows_plan_v1_and_asks_for_an_update_once_test_cases_are_approved(client, ais):
    pid = make_project(client, "guided", approved=True)
    assert client.post(api(pid, "test-plan")).status_code == 201  # v1, on estimates
    client.post(api(pid, "test-plan/approval"))
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    client.post(api(pid, "test-cases"))
    plan = client.get(api(pid, "test-plan")).json()
    assert plan["needs_review"] is False  # draft test cases: v1 is still right
    client.post(api(pid, "test-cases/approval"))
    plan = client.get(api(pid, "test-plan")).json()
    assert plan["review_reasons"] == [
        "Test cases were approved after this plan was made. Update the plan to use the real numbers."
    ]
    v2 = client.post(api(pid, "test-plan")).json()
    assert v2["version"] == 2 and v2["needs_review"] is False


def test_switching_the_mode_changes_what_happens_next(client, ais):
    pid = make_project(client)
    assert client.post(accept(api(pid, "test-plan"))).status_code == 201
    client.patch(f"/api/projects/{pid}", json={"workflow_mode": "guided"})
    assert client.post(accept(api(pid, "test-plan"))).status_code == 409
    client.patch(f"/api/projects/{pid}", json={"workflow_mode": "flexible"})
    assert client.post(accept(api(pid, "test-plan"))).status_code == 201
