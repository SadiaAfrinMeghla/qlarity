"""Tests for the workflow mode and the built-from record (chunk 14 step 1)."""

from alembic import command
from sqlalchemy import create_engine, text

from backend.app.db.migrate import alembic_config

from .test_test_cases_api import ai, project, url  # noqa: F401  (fixtures)


def entry(kind, version=None, approved=True):
    return {"type": kind, "version": version, "approved": approved}


def simple(entries):
    return [{k: e[k] for k in ("type", "version", "approved")} for e in entries]


# ---- the mode ----


def test_a_new_project_is_flexible_and_the_mode_can_change(client):
    created = client.post("/api/projects", json={"name": "Apex"}).json()
    assert created["workflow_mode"] == "flexible"
    pid = created["id"]
    assert client.patch(f"/api/projects/{pid}", json={"workflow_mode": "guided"}).json()["workflow_mode"] == "guided"
    assert client.get(f"/api/projects/{pid}").json()["workflow_mode"] == "guided"
    assert client.get("/api/projects").json()[0]["workflow_mode"] == "guided"


def test_a_project_can_be_created_guided(client):
    created = client.post("/api/projects", json={"name": "Strict", "workflow_mode": "guided"})
    assert created.json()["workflow_mode"] == "guided"


def test_the_mode_must_be_flexible_or_guided(client):
    pid = client.post("/api/projects", json={"name": "Apex"}).json()["id"]
    for bad in ("strict", "", None, 1):
        assert client.patch(f"/api/projects/{pid}", json={"workflow_mode": bad}).status_code == 422
    assert client.post("/api/projects", json={"name": "Two", "workflow_mode": "x"}).status_code == 422
    assert client.get(f"/api/projects/{pid}").json()["workflow_mode"] == "flexible"


def test_changing_only_the_mode_is_an_edit(client):
    created = client.post("/api/projects", json={"name": "Apex"}).json()
    same = client.patch(f"/api/projects/{created['id']}", json={"workflow_mode": "flexible"}).json()
    assert same["updated_at"] == created["updated_at"]  # no change, no new timestamp


# ---- the record ----


def test_a_plan_records_the_requirements_and_the_test_cases_it_was_built_from(client, project, ai):  # noqa: F811
    client.post(url(project))
    client.post(url(project, "/approval"))
    plan = client.post(f"/api/projects/{project}/test-plan").json()  # the plan is written last
    assert simple(plan["built_from"]) == [entry("requirements", None, True), entry("test_cases", 1, True)]
    assert plan["built_from"][1]["id"] is not None


def test_scenarios_record_only_the_requirements(client, project, ai):  # noqa: F811
    scenarios = client.get(f"/api/projects/{project}/scenarios").json()
    assert simple(scenarios["built_from"]) == [entry("requirements", None, True)]


def test_test_cases_record_the_scenarios_and_requirements(client, project, ai):  # noqa: F811
    body = client.post(url(project)).json()
    assert simple(body["built_from"]) == [entry("scenarios", 1, True), entry("requirements", None, True)]


def test_editing_an_approved_set_keeps_what_it_was_built_from(client, project, ai):  # noqa: F811
    client.post(url(project))
    client.post(url(project, "/approval"))
    before = client.get(url(project)).json()["built_from"]
    edited = client.post(
        url(project, "/items"),
        json={"scenario_code": "TS-001", "title": "Verify ten items", "steps": "1. Add ten", "expected_result": "Ten"},
    ).json()
    assert edited["version"] == 2 and edited["built_from"] == before


def test_the_record_is_not_changed_by_later_changes(client, project, ai):  # noqa: F811
    client.post(url(project))
    saved = client.get(url(project)).json()["built_from"]
    client.delete(f"/api/projects/{project}/requirements/approval")  # reopen the requirements
    assert client.get(url(project)).json()["built_from"] == saved


# ---- the migration ----


def database_at_0007(tmp_path):
    """Two projects with a plan, scenarios and test cases made before the record existed."""
    url_ = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url_), "0007")
    engine = create_engine(url_)
    with engine.begin() as c:
        for name in ("alpha", "beta"):
            c.execute(
                text(
                    "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at) "
                    "VALUES (:n, '', '', 'Web application', 'NOT_STARTED', '2026-12-01', '2026-12-01')"
                ),
                {"n": name},
            )
        c.execute(
            text(
                "INSERT INTO test_plans (project_id, version, sections, warnings, notes, status, provider, model, "
                "requirements_approved_at, created_at, approved_at) VALUES (1, 1, '[]', '[]', '', 'APPROVED', 'x', "
                "'', '2026-12-01', '2026-12-01', '2026-12-01')"
            )
        )
        c.execute(
            text(
                "INSERT INTO scenario_sets (project_id, version, status, warnings, provider, model, plan_id, "
                "requirements_approved_at, created_at) VALUES (1, 1, 'APPROVED', '[]', 'x', '', 1, '2026-12-01', "
                "'2026-12-01'), (2, 1, 'DRAFT', '[]', 'x', '', NULL, NULL, '2026-12-01')"
            )
        )
        c.execute(
            text(
                "INSERT INTO test_case_sets (project_id, version, status, warnings, provider, model, scenario_set_id, "
                "created_at) VALUES (1, 1, 'DRAFT', '[]', 'x', '', 1, '2026-12-01')"
            )
        )
    engine.dispose()
    return url_


def test_the_migration_fills_in_the_record_and_keeps_existing_projects_guided(tmp_path):
    url_ = database_at_0007(tmp_path)
    command.upgrade(alembic_config(url_), "head")
    engine = create_engine(url_)
    import json

    with engine.connect() as c:
        modes = c.execute(text("SELECT workflow_mode FROM projects")).scalars().all()
        plan = json.loads(c.execute(text("SELECT built_from FROM test_plans")).scalar())
        scenarios = [
            json.loads(v) for v in c.execute(text("SELECT built_from FROM scenario_sets ORDER BY id")).scalars()
        ]
        cases = json.loads(c.execute(text("SELECT built_from FROM test_case_sets")).scalar())
    assert modes == ["guided", "guided"]
    assert plan == [{"type": "requirements", "id": None, "version": None, "approved": True}]
    assert scenarios[0] == [
        {"type": "requirements", "id": None, "version": None, "approved": True},
        {"type": "plan", "id": 1, "version": 1, "approved": True},
    ]
    assert scenarios[1] == [{"type": "requirements", "id": None, "version": None, "approved": False}]  # no plan
    assert cases == [
        {"type": "scenarios", "id": 1, "version": 1, "approved": True},
        {"type": "plan", "id": 1, "version": 1, "approved": True},
        {"type": "requirements", "id": None, "version": None, "approved": True},
    ]
    engine.dispose()


def test_the_migration_can_be_undone(tmp_path):
    url_ = database_at_0007(tmp_path)
    command.upgrade(alembic_config(url_), "head")
    command.downgrade(alembic_config(url_), "0007")
    engine = create_engine(url_)
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM projects")).scalar() == 2
        columns = [row[1] for row in c.execute(text("PRAGMA table_info(test_plans)"))]
    assert "built_from" not in columns
    engine.dispose()
