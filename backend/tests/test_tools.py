"""Sidebar tools on their own: a requirements document in, a test plan (or scenarios, or test cases) out.

No project flow and no approvals. The run is kept in the tool's history (a hidden project marked with the tool)
and can be moved into a normal project later.
"""

import pytest

from backend.app.ai.fake import FakeProvider

from .test_feature_workflow import PLAN, analysis, case, requirement, scenario


@pytest.fixture
def fakes(monkeypatch):
    found = {name: FakeProvider(answer={}) for name in ("analysis", "scenarios", "test_cases", "test_plans")}
    for name, fake in found.items():
        monkeypatch.setattr(f"backend.app.api.{name}.get_provider", lambda fake=fake, **kw: fake)
    found["analysis"].answer = analysis(requirement("A", "Sign in", "login.txt"))
    found["scenarios"].answer = {"scenarios": [scenario("REQ-001", "Verify sign in")]}
    found["test_cases"].answer = {"test_cases": [case("TS-001", "Verify sign in works")]}
    found["test_plans"].answer = PLAN
    return found


def run(client, tool, data=None, name="login.txt"):
    files = [("files", (name, b"LOG-1 A user signs in with email and password.", "text/plain"))] if name else []
    return client.post(f"/api/tools/{tool}/runs", files=files or None, data=data)


def projects(client):
    return {p["name"]: p["tool"] for p in client.get("/api/projects").json()}


def test_a_test_plan_straight_from_a_document(client, fakes):
    response = run(client, "plan")
    assert response.status_code == 201, response.text
    body = response.json()
    pid = body["project"]["id"]
    assert body["steps"] == ["analysis", "plan"] and body["project"]["tool"] == "plan"
    assert body["project"]["name"] == "QA Test Plan · login.txt"  # the app sends a name with local time
    assert client.get(f"/api/projects/{pid}/test-plan").json()["version"] == 1  # no approval was asked for
    assert projects(client) == {body["project"]["name"]: "plan"}  # listed with its tool, so the app can hide it


def test_test_cases_straight_from_a_document_in_the_teams_format(client, fakes):
    fmt = client.get("/api/test-case-formats/default").json()
    fid = client.post("/api/test-case-formats", json={**fmt, "name": "Ours"}).json()["id"]
    response = run(client, "test_cases", {"name": "Login cases", "test_case_format_id": str(fid)})
    body = response.json()
    assert body["steps"] == ["analysis", "scenarios", "test_cases"]
    assert (body["project"]["name"], body["project"]["test_case_format_id"]) == ("Login cases", fid)
    cases = client.get(f"/api/projects/{body['project']['id']}/test-cases").json()
    assert [c["title"] for c in cases["test_cases"]] == ["Verify sign in works"]


def test_pasted_text_works_and_the_same_name_twice_gets_a_number(client, fakes):
    first = run(client, "analysis", {"pasted_text": "Users sign in.", "name": "Login"}, name=None).json()
    second = run(client, "analysis", {"pasted_text": "Users sign in.", "name": "Login"}, name=None).json()
    assert (first["project"]["name"], second["project"]["name"]) == ("Login", "Login (2)")
    assert first["steps"] == ["analysis"]


def test_nothing_to_read_or_an_unknown_format_is_refused_and_nothing_is_kept(client, fakes):
    assert (
        run(client, "plan", name=None).json()["detail"] == "Upload a requirements file or paste the requirements first."
    )
    refused = run(client, "test_cases", {"test_case_format_id": "999"})
    assert refused.status_code == 422 and refused.json()["detail"] == "That test case format does not exist."
    assert run(client, "plan", name="notes.exe").status_code == 422
    assert projects(client) == {}


def test_a_failed_first_step_keeps_nothing_and_a_failed_later_step_keeps_the_earlier_ones(client, fakes):
    fakes["analysis"].answer = {"bad": "shape"}
    assert run(client, "plan").status_code == 502 and projects(client) == {}

    fakes["analysis"].answer = analysis(requirement("A", "Sign in", "login.txt"))
    fakes["test_cases"].answer = {"test_cases": []}
    failed = run(client, "test_cases")
    assert failed.status_code == 502 and "kept in the tool's history" in failed.json()["detail"]
    ((name, tool),) = projects(client).items()
    pid = next(p["id"] for p in client.get("/api/projects").json())
    assert tool == "test_cases" and client.get(f"/api/projects/{pid}/scenarios").status_code == 200


def test_a_run_is_moved_into_a_project(client, fakes):
    pid = run(client, "plan").json()["project"]["id"]
    client.post("/api/projects", json={"name": "Taken"})
    assert client.post(f"/api/tools/runs/{pid}/move", json={"name": "taken"}).status_code == 409
    moved = client.post(f"/api/tools/runs/{pid}/move", json={"name": "Bakery CMS"}).json()
    assert (moved["name"], moved["tool"]) == ("Bakery CMS", None)
    assert client.post(f"/api/tools/runs/{pid}/move", json={"name": "Again"}).status_code == 404  # already a project
