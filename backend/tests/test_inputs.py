"""Tests for GET /api/projects/{id}/inputs/{output}: what a new output would be built from (chunk 14 step 3)."""

from .test_workflow_modes import accept, ais, api, make_project  # noqa: F401  (ais is a fixture)


def check(client, pid, output):
    response = client.get(api(pid, f"inputs/{output}"))
    assert response.status_code == 200
    return response.json()


def kinds(body):
    return [(e["type"], e["version"], e["approved"]) for e in body["built_from"]]


def test_a_project_without_requirements_is_blocked_for_everything(client, ais):  # noqa: F811
    pid = make_project(client, analysed=False)
    for output in ("plan", "scenarios"):
        body = check(client, pid, output)
        assert body["can_create"] is False and "Run the Requirement Analysis first" in body["blocked"]
        assert body["warnings"] == [] and body["built_from"] == []
    body = check(client, pid, "test-cases")
    assert body["can_create"] is False and "no test scenarios yet" in body["blocked"]


def test_flexible_mode_lists_warnings_and_what_it_would_use(client, ais):  # noqa: F811
    pid = make_project(client)  # analysed, not approved
    plan = check(client, pid, "plan")
    assert plan["can_create"] is True and plan["blocked"] == "" and plan["mode"] == "flexible"
    assert len(plan["warnings"]) == 1 and "Approve the requirements first" in plan["warnings"][0]  # v1 needs no cases
    assert kinds(plan) == [("requirements", None, False)]

    scenarios = check(client, pid, "scenarios")
    assert scenarios["can_create"] is True and len(scenarios["warnings"]) == 1  # no plan needed
    assert kinds(scenarios) == [("requirements", None, False)]


def test_nothing_to_warn_about_when_everything_is_approved(client, ais):  # noqa: F811
    pid = make_project(client, approved=True)
    scenarios = check(client, pid, "scenarios")
    assert scenarios["warnings"] == [] and kinds(scenarios) == [("requirements", None, True)]
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    cases = check(client, pid, "test-cases")
    assert cases["warnings"] == [] and kinds(cases) == [("scenarios", 1, True), ("requirements", None, True)]
    client.post(api(pid, "test-cases"))
    client.post(api(pid, "test-cases/approval"))
    plan = check(client, pid, "plan")
    assert plan["warnings"] == [] and kinds(plan) == [("requirements", None, True), ("test_cases", 1, True)]


def test_it_suggests_the_newest_test_cases_even_when_they_are_a_draft(client, ais):  # noqa: F811
    pid = make_project(client, approved=True)
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    client.post(api(pid, "test-cases"))
    body = check(client, pid, "plan")
    assert kinds(body) == [("requirements", None, True), ("test_cases", 1, False)]
    assert body["warnings"] == []  # draft test cases are not a problem: the plan uses estimates for them


def test_guided_mode_turns_warnings_into_a_lock(client, ais):  # noqa: F811
    pid = make_project(client, "guided")
    body = check(client, pid, "scenarios")
    assert body["can_create"] is False and body["mode"] == "guided"
    assert body["blocked"] == "Approve the requirements first."  # the same words generating would give
    assert body["warnings"] == [] and body["built_from"] == []


def test_the_check_matches_what_generating_does(client, ais):  # noqa: F811
    pid = make_project(client)
    suggested = check(client, pid, "scenarios")
    assert client.post(api(pid, "scenarios")).status_code == 409  # warnings need accepting
    made = client.post(accept(api(pid, "scenarios"))).json()
    assert [(e["type"], e["approved"]) for e in made["built_from"]] == [
        (e["type"], e["approved"]) for e in suggested["built_from"]
    ]


def test_the_check_uses_no_ai_and_saves_nothing(client, ais):  # noqa: F811
    pid = make_project(client)
    for output in ("plan", "scenarios", "test-cases"):
        check(client, pid, output)
    assert all(fake.calls == [] or name == "analysis" for name, fake in ais.items())
    assert client.get(api(pid, "test-plan")).status_code == 404
    assert client.get(api(pid, "scenarios")).status_code == 404


def test_unknown_project_and_unknown_output(client, ais):  # noqa: F811
    assert client.get("/api/projects/999/inputs/plan").status_code == 404
    pid = make_project(client)
    assert client.get(api(pid, "inputs/rtm")).status_code == 422
    assert client.get("/api/projects/0/inputs/plan").status_code == 422
