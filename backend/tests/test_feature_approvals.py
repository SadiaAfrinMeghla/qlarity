"""Approval per feature: a QA can finish one feature (Login) while another (Payment) is still in progress.

Requirements, scenarios and test cases are approved one feature at a time. A version counts as Approved only when
every feature in it is approved, and a change to one feature never un-approves or flags another.
"""

import pytest

from backend.app.ai.fake import FakeProvider

from .test_feature_workflow import PLAN, analysis, api, case, requirement, scenario
from .test_features_api import add, new_project, upload


@pytest.fixture
def fakes(monkeypatch):
    """One fake AI per agent. Tests set `.answer` before each call."""
    found = {name: FakeProvider(answer={}) for name in ("analysis", "scenarios", "test_cases", "test_plans")}
    for name, fake in found.items():
        monkeypatch.setattr(f"backend.app.api.{name}.get_provider", lambda fake=fake, **kw: fake)
    found["test_plans"].answer = PLAN
    return found


def question(key, text):
    return {"requirement_key": key, "question": text, "reason": "", "suggested_answer": ""}


@pytest.fixture
def shop(client, fakes):
    """Login (REQ-001) and Payment (REQ-002, with one open question Q-01). Nothing approved."""
    pid = new_project(client)
    login, pay = add(client, pid, "Login"), add(client, pid, "Payment")
    upload(client, pid, "login.txt", [login])
    upload(client, pid, "pay.txt", [pay])
    fakes["analysis"].answer = {
        **analysis(requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt")),
        "questions": [question("B", "Which cards?")],
    }
    assert client.post(api(pid, "analysis"), json={}).status_code == 201
    return pid, login, pay


def approval(client, pid):
    body = client.get(api(pid, "requirements/approval")).json()
    return body["approved"], {row["name"]: row["approved"] for row in body["features"]}


def rows(body):
    return {row["name"]: row["status"] for row in body["features"]}


# ---- requirements ----


def test_one_feature_is_approved_while_another_still_has_an_open_question(client, shop):
    pid, login, pay = shop
    blocked = client.post(api(pid, f"requirements/approval?feature_id={pay}"))
    assert blocked.status_code == 409 and "still open for this feature" in blocked.json()["detail"]

    assert client.post(api(pid, f"requirements/approval?feature_id={login}")).status_code == 200
    assert approval(client, pid) == (False, {"General": False, "Login": True, "Payment": False})

    client.put(api(pid, "questions/Q-01/answer"), json={"answer": "Visa"})
    client.post(api(pid, f"requirements/approval?feature_id={pay}"))
    assert approval(client, pid) == (True, {"General": False, "Login": True, "Payment": True})  # the whole project


def test_a_change_un_approves_only_its_own_feature(client, shop):
    pid, login, pay = shop
    client.put(api(pid, "questions/Q-01/answer"), json={"answer": "Visa"})
    client.post(api(pid, "requirements/approval"))  # every feature
    client.patch(api(pid, "requirements/REQ-002"), json={"description": "Visa only"})
    assert approval(client, pid) == (False, {"General": False, "Login": True, "Payment": False})


def test_answering_a_question_un_approves_only_its_feature(client, shop):
    pid, login, pay = shop
    client.put(api(pid, "questions/Q-01/answer"), json={"answer": "Visa"})
    client.post(api(pid, "requirements/approval"))
    client.put(api(pid, "questions/Q-01/answer"), json={"answer": "Visa and Mastercard"})
    assert approval(client, pid) == (False, {"General": False, "Login": True, "Payment": False})


def test_reopening_one_feature_and_an_unknown_feature(client, shop):
    pid, login, _ = shop
    client.post(api(pid, f"requirements/approval?feature_id={login}"))
    assert client.delete(api(pid, f"requirements/approval?feature_id={login}")).status_code == 200
    assert approval(client, pid)[1]["Login"] is False
    assert client.delete(api(pid, f"requirements/approval?feature_id={login}")).status_code == 409
    assert client.post(api(pid, "requirements/approval?feature_id=9999")).status_code == 422


# ---- scenarios and test cases ----


@pytest.fixture
def approved(client, fakes, shop):
    """shop with every requirement approved and scenarios TS-001 (Login) and TS-002 (Payment) as a draft."""
    pid, login, pay = shop
    client.put(api(pid, "questions/Q-01/answer"), json={"answer": "Visa"})
    client.post(api(pid, "requirements/approval"))
    fakes["scenarios"].answer = {
        "scenarios": [scenario("REQ-001", "Verify sign in"), scenario("REQ-002", "Verify pay")]
    }
    assert client.post(api(pid, "scenarios")).status_code == 201
    return pid, login, pay


def test_scenarios_are_approved_one_feature_at_a_time(client, approved):
    pid, login, pay = approved
    body = client.post(api(pid, f"scenarios/approval?feature_id={login}")).json()
    assert rows(body) == {"Login": "Approved", "Payment": "Draft"} and body["status"] == "Draft"
    again = client.post(api(pid, f"scenarios/approval?feature_id={login}"))
    assert again.status_code == 409 and "already approved" in again.json()["detail"]
    body = client.post(api(pid, f"scenarios/approval?feature_id={pay}")).json()
    assert body["status"] == "Approved"  # every feature is approved, so the version is


def test_remaking_one_features_scenarios_keeps_the_others_approval(client, fakes, approved):
    pid, login, pay = approved
    client.post(api(pid, "scenarios/approval"))
    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-002", "Verify card")]}
    body = client.post(api(pid, f"scenarios?feature_id={pay}")).json()
    assert body["version"] == 2 and rows(body) == {"Login": "Approved", "Payment": "Draft"}


def test_editing_one_features_scenario_keeps_the_others_approval(client, approved):
    pid, login, pay = approved
    client.post(api(pid, "scenarios/approval"))
    body = client.patch(api(pid, "scenarios/items/TS-002"), json={"title": "Verify paying by card"}).json()
    assert body["version"] == 2 and rows(body) == {"Login": "Approved", "Payment": "Draft"}


def test_guided_mode_needs_only_the_features_own_approvals(client, fakes, shop):
    pid, login, pay = shop
    client.patch(f"/api/projects/{pid}", json={"workflow_mode": "guided"})
    client.post(api(pid, f"requirements/approval?feature_id={login}"))  # Payment still has an open question
    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-001", "Verify sign in")]}
    assert client.post(api(pid, f"scenarios?feature_id={login}")).status_code == 201
    blocked = client.post(api(pid, f"scenarios?feature_id={pay}"))
    assert blocked.status_code == 409 and blocked.json()["detail"] == "Approve this feature's requirements first."

    blocked = client.post(api(pid, f"test-cases?feature_id={login}"))
    assert blocked.status_code == 409 and "Approve the test scenarios first" in blocked.json()["detail"]
    client.post(api(pid, f"scenarios/approval?feature_id={login}"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Sign in works")]}
    assert client.post(api(pid, f"test-cases?feature_id={login}")).status_code == 201
    assert client.post(api(pid, f"test-cases/approval?feature_id={login}")).status_code == 200


@pytest.fixture
def with_cases(client, fakes, approved):
    """approved, plus approved scenarios and approved test cases TC-001 (Login) and TC-002 (Payment)."""
    pid, login, pay = approved
    client.post(api(pid, "scenarios/approval"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Sign in works"), case("TS-002", "Pay works")]}
    client.post(api(pid, "test-cases"))
    assert client.post(api(pid, "test-cases/approval")).status_code == 200
    return pid, login, pay


def test_a_new_features_scenarios_do_not_put_other_features_test_cases_in_review(client, fakes, with_cases):
    pid, _, _ = with_cases
    wishlist = add(client, pid, "Wishlist")
    upload(client, pid, "wish.txt", [wishlist])
    fakes["analysis"].answer = analysis(requirement("W", "Save for later", "wish.txt"))
    client.post(api(pid, "analysis"), json={"feature_ids": [wishlist]})
    client.post(api(pid, "requirements/approval"))
    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-003", "Verify saving")]}
    client.post(api(pid, f"scenarios?feature_id={wishlist}"))

    body = client.get(api(pid, "test-cases")).json()
    reviews = {row["name"]: row["needs_review"] for row in body["features"]}
    assert reviews == {"Login": False, "Payment": False, "Wishlist": False}  # Login and Payment are untouched
    assert rows(body) == {"Login": "Approved", "Payment": "Approved", "Wishlist": "Not started"}
    assert "TS-003 was added after these test cases were made." in body["review_reasons"]  # the version as a whole


def test_making_one_features_cases_does_not_hide_a_change_in_another_feature(client, fakes, with_cases):
    pid, login, pay = with_cases
    client.patch(api(pid, "scenarios/items/TS-002"), json={"description": "Card payments only"})
    client.post(api(pid, "scenarios/approval"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Sign in with email works")]}
    body = client.post(api(pid, f"test-cases?feature_id={login}")).json()
    payment = next(row for row in body["features"] if row["name"] == "Payment")
    assert payment["needs_review"] is True
    assert payment["review_reasons"] == ["TS-002 changed after these test cases were made."]

    body = client.post(api(pid, f"test-cases/review?feature_id={pay}")).json()
    assert {row["name"]: row["needs_review"] for row in body["features"]} == {"Login": False, "Payment": False}


def test_the_plan_uses_real_numbers_for_approved_features_and_estimates_for_the_rest(client, fakes, approved):
    pid, login, pay = approved
    client.patch(f"/api/projects/{pid}", json={"workflow_mode": "guided"})
    client.post(api(pid, "scenarios/approval"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Sign in works"), case("TS-002", "Pay works")]}
    client.post(api(pid, "test-cases"))
    client.post(api(pid, f"test-cases/approval?feature_id={login}"))
    plan = client.post(api(pid, "test-plan")).json()
    sent = fakes["test_plans"].calls[-1]["content"]
    assert "- Login [ACTUAL]: requirements REQ-001; 1 scenarios; 1 test cases" in sent
    assert "- Payment [ESTIMATE, test cases not approved yet]: 1 requirements (REQ-002)" in sent
    status = next(s for s in plan["sections"] if s["key"] == "design_status")["body"]
    assert "| Login | 1 | 1 | 1 | Approved test cases |" in status
    assert "Estimated: Payment. Update the plan once their test cases are approved." in status

    client.post(api(pid, f"test-cases/approval?feature_id={pay}"))  # the same version, now fully approved
    reasons = client.get(api(pid, "test-plan")).json()["review_reasons"]
    assert reasons == ["Test cases were approved after this plan was made. Update the plan to use the real numbers."]
