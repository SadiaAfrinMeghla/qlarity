"""The QA workflow by feature: scenarios and test cases per feature, then the plan last with real numbers.

Order: requirements -> scenarios -> test cases -> plan. Making scenarios or test cases for one feature replaces only
that feature's items; the others are copied unchanged (test results included), and new codes never reuse old ones.
"""

import pytest

from backend.app.agents.qa_plan import SECTIONS
from backend.app.ai.fake import FakeProvider

from .test_features_api import add, new_project, upload


def requirement(key, title, source):
    return {"key": key, "module": "Shop", "title": title, "description": "", "type": "Functional",
            "status": "Confirmed", "source": source, "quote": ""}  # fmt: skip


def analysis(*requirements):
    return {"objective": "Shop", "summary": "", "functions": [], "requirements": list(requirements), "missing": [],
            "vague": [], "conflicts": [], "edge_cases": [], "questions": []}  # fmt: skip


def scenario(code, title):
    return {"requirement_codes": [code], "module": "Shop", "title": title, "description": "", "type": "Positive",
            "priority": "High"}  # fmt: skip


def case(scenario_code, title, priority="High"):
    return {"scenario_code": scenario_code, "title": title, "preconditions": "", "test_data": "",
            "steps": ["Do it"], "expected_result": "It works", "priority": priority, "automation": "No"}  # fmt: skip


PLAN = {key: f"{title}." for key, title, _ in SECTIONS}


@pytest.fixture
def fakes(monkeypatch):
    """One fake AI per agent. Tests set `.answer` before each call."""
    found = {name: FakeProvider(answer={}) for name in ("analysis", "scenarios", "test_cases", "test_plans")}
    for name, fake in found.items():
        monkeypatch.setattr(f"backend.app.api.{name}.get_provider", lambda fake=fake, **kw: fake)
    found["test_plans"].answer = PLAN
    return found


@pytest.fixture
def shop(client, fakes):
    """Login (REQ-001) and Payment (REQ-002), each from its own file; requirements approved."""
    pid = new_project(client)
    login, pay = add(client, pid, "Login"), add(client, pid, "Payment")
    upload(client, pid, "login.txt", [login])
    upload(client, pid, "pay.txt", [pay])
    fakes["analysis"].answer = analysis(requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt"))
    assert client.post(f"/api/projects/{pid}/analysis", json={}).status_code == 201
    assert client.post(f"/api/projects/{pid}/requirements/approval").status_code == 200
    return pid, login, pay


def api(pid, path):
    return f"/api/projects/{pid}/{path}"


def scenarios_of(body):
    return [(s["code"], s["title"], s["feature_id"]) for s in body["scenarios"]]


# ---- scenarios per feature ----


def test_scenarios_for_one_feature_replace_only_that_features_scenarios(client, fakes, shop):
    pid, login, pay = shop
    fakes["scenarios"].answer = {
        "scenarios": [scenario("REQ-001", "Verify sign in"), scenario("REQ-002", "Verify pay")]
    }
    first = client.post(api(pid, "scenarios")).json()
    assert scenarios_of(first) == [("TS-001", "Verify sign in", login), ("TS-002", "Verify pay", pay)]

    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-002", "Verify card"), scenario("REQ-002", "Verify Amex")]}
    second = client.post(api(pid, f"scenarios?feature_id={pay}"))
    assert second.status_code == 201
    assert scenarios_of(second.json()) == [
        ("TS-001", "Verify sign in", login),  # Login's scenario: kept, same code
        ("TS-003", "Verify card", pay),  # new codes after the highest used; TS-002 is never reused
        ("TS-004", "Verify Amex", pay),
    ]
    sent = fakes["scenarios"].calls[-1]["content"]
    assert "REQ-002" in sent and "REQ-001" not in sent  # only the chosen feature's requirements
    assert second.json()["version"] == 2 and second.json()["needs_review"] is False


def test_a_feature_without_requirements_or_an_unknown_feature_is_refused_before_the_ai(client, fakes, shop):
    pid, _, _ = shop
    empty = add(client, pid, "Wishlist")
    refused = client.post(api(pid, f"scenarios?feature_id={empty}"))
    assert refused.status_code == 409 and "This feature has no requirements yet" in refused.json()["detail"]
    assert client.post(api(pid, "scenarios?feature_id=9999")).status_code == 422
    assert fakes["scenarios"].calls == []


# ---- test cases per feature ----


@pytest.fixture
def with_cases(client, fakes, shop):
    """shop, plus approved scenarios TS-001 (Login) and TS-002 (Payment), and approved test cases TC-001, TC-002."""
    pid, login, pay = shop
    fakes["scenarios"].answer = {
        "scenarios": [scenario("REQ-001", "Verify sign in"), scenario("REQ-002", "Verify pay")]
    }
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Sign in works"), case("TS-002", "Pay works", "Low")]}
    client.post(api(pid, "test-cases"))
    assert client.post(api(pid, "test-cases/approval")).status_code == 200
    return pid, login, pay


def test_test_cases_for_one_feature_keep_the_other_features_cases_and_their_results(client, fakes, with_cases):
    pid, login, pay = with_cases
    client.put(api(pid, "test-cases/items/TC-001/result"), json={"status": "Passed", "actual_result": "ok"})
    fakes["test_cases"].answer = {"test_cases": [case("TS-002", "Visa works"), case("TS-002", "Amex fails")]}
    body = client.post(api(pid, f"test-cases?feature_id={pay}")).json()
    rows = [(c["code"], c["title"], c["feature_id"], c["execution_status"]) for c in body["test_cases"]]
    assert rows == [
        ("TC-001", "Sign in works", login, "Passed"),  # Login's case and its result: kept
        ("TC-003", "Visa works", pay, "Not tested"),
        ("TC-004", "Amex fails", pay, "Not tested"),
    ]
    sent = fakes["test_cases"].calls[-1]["content"]
    assert "TS-002" in sent and "TS-001" not in sent


def test_test_cases_for_a_feature_without_scenarios_are_refused(client, fakes, with_cases):
    pid, _, _ = with_cases
    wishlist = add(client, pid, "Wishlist")
    refused = client.post(api(pid, f"test-cases?feature_id={wishlist}"))
    assert refused.status_code == 409 and "has no test scenarios yet" in refused.json()["detail"]


# ---- the plan, last ----


def test_the_plan_is_given_real_numbers_per_feature(client, fakes, with_cases):
    pid, _, _ = with_cases
    plan = client.post(api(pid, "test-plan"))
    assert plan.status_code == 201
    sent = fakes["test_plans"].calls[0]["content"]
    assert "- Login [ACTUAL]: requirements REQ-001; 1 scenarios; 1 test cases (High 1, Medium 0, Low 0)" in sent
    assert "- Payment [ACTUAL]: requirements REQ-002; 1 scenarios; 1 test cases (High 0, Medium 0, Low 1)" in sent
    assert "- Total: 2 approved test cases" in sent
    assert "changes" not in [s["key"] for s in plan.json()["sections"]]  # a first version has nothing to compare


def test_a_second_plan_lists_what_changed_since_the_first(client, fakes, with_cases):
    pid, _, pay = with_cases
    client.post(api(pid, "test-plan"))
    client.post(api(pid, "test-plan/approval"))

    # The client asks for a new feature: add it, analyse only it, make its scenarios and test cases.
    wishlist = add(client, pid, "Wishlist")
    upload(client, pid, "wish.txt", [wishlist])
    fakes["analysis"].answer = analysis(requirement("W", "Save for later", "wish.txt"))
    client.post(api(pid, "analysis"), json={"feature_ids": [wishlist]})
    client.post(api(pid, "requirements/approval"))
    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-003", "Verify saving")]}
    client.post(api(pid, f"scenarios?feature_id={wishlist}"))
    client.post(api(pid, "scenarios/approval"))
    fakes["test_cases"].answer = {"test_cases": [case("TS-003", "Save works")]}
    client.post(api(pid, f"test-cases?feature_id={wishlist}"))
    client.post(api(pid, "test-cases/approval"))

    old = client.get(api(pid, "test-plan")).json()
    assert old["needs_review"] is True
    assert "The test cases changed after the plan was made." in old["review_reasons"]

    plan = client.post(api(pid, "test-plan")).json()
    assert plan["version"] == 2
    assert [s["key"] for s in plan["sections"]][-2:] == ["design_status", "changes"]
    changes = plan["sections"][-1]
    assert (changes["key"], changes["title"]) == ("changes", "Changes since v1")
    assert "- New features: Wishlist." in changes["body"]
    assert "- New requirements: REQ-003 Save for later (Wishlist)." in changes["body"]
    assert "- Test cases: v1 (2 test cases) -> v2 (3 test cases)." in changes["body"]
    assert client.get(api(pid, "test-plan/versions")).json()[1]["version"] == 1  # v1 stays in the history

    edited = client.put(api(pid, "test-plan/sections/changes"), json={"body": "- Wishlist added for release 2."})
    assert edited.status_code == 200 and edited.json()["sections"][-1]["body"] == "- Wishlist added for release 2."


def test_a_changed_requirement_is_listed_in_the_next_plan(client, fakes, with_cases):
    pid, _, _ = with_cases
    client.post(api(pid, "test-plan"))
    client.patch(api(pid, "requirements/REQ-002"), json={"description": "Visa only"})
    plan = client.post(api(pid, "test-plan?accept_warnings=true")).json()
    assert "- Changed requirements: REQ-002 Pay (Payment)." in plan["sections"][-1]["body"]


def test_the_changes_section_cannot_be_edited_on_a_first_version(client, fakes, with_cases):
    pid, _, _ = with_cases
    client.post(api(pid, "test-plan"))
    assert client.put(api(pid, "test-plan/sections/changes"), json={"body": "x"}).status_code == 404
