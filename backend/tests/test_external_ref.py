"""The optional external reference (a Jira key) on a requirement: a person's pointer, not part of its content."""

from alembic import command
from sqlalchemy import create_engine, text

from backend.app.db.migrate import alembic_config

from .test_clarifications_api import approve_all, project  # noqa: F401  (project is a fixture)


def requirements(client, pid):
    return {r["code"]: r for r in client.get(f"/api/projects/{pid}/requirements").json()}


def test_a_requirement_starts_without_one_and_can_get_one(client, project):  # noqa: F811
    assert requirements(client, project)["REQ-001"]["external_ref"] == ""
    response = client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": "  SHOP-123 "})
    assert response.status_code == 200 and response.json()["external_ref"] == "SHOP-123"
    cleared = client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": ""})
    assert cleared.json()["external_ref"] == ""


def test_a_manual_requirement_can_be_added_with_one(client, project):  # noqa: F811
    body = client.post(f"/api/projects/{project}/requirements", json={"title": "Logout", "external_ref": "SHOP-9"})
    assert body.json()["external_ref"] == "SHOP-9"


def test_it_has_a_length_limit(client, project):  # noqa: F811
    response = client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": "x" * 101})
    assert response.status_code == 422


def test_changing_only_the_reference_keeps_the_approval(client, project):  # noqa: F811
    approve_all(client, project)
    client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": "SHOP-123"})
    assert client.get(f"/api/projects/{project}/requirements/approval").json()["approved"] is True
    client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": "SHOP-1", "title": "Cart"})
    assert client.get(f"/api/projects/{project}/requirements/approval").json()["approved"] is False


def test_the_reference_does_not_put_the_plan_in_review(client, project, monkeypatch):  # noqa: F811
    from backend.app.agents.qa_plan import SECTIONS
    from backend.app.ai.fake import FakeProvider

    approve_all(client, project)
    plan = FakeProvider(answer={key: f"{title}." for key, title, _ in SECTIONS})
    monkeypatch.setattr("backend.app.api.test_plans.get_provider", lambda **kwargs: plan)
    assert client.post(f"/api/projects/{project}/test-plan?accept_warnings=true").status_code == 201
    client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"external_ref": "SHOP-123"})
    assert client.get(f"/api/projects/{project}/test-plan").json()["needs_review"] is False


def test_a_new_analysis_keeps_the_reference_of_a_requirement_that_comes_back(client, project):  # noqa: F811
    client.patch(f"/api/projects/{project}/requirements/REQ-002", json={"external_ref": "SHOP-7"})
    client.post(f"/api/projects/{project}/analysis", json={"pasted_text": "again"})  # same answer: same codes
    assert requirements(client, project)["REQ-002"]["external_ref"] == "SHOP-7"


def test_the_migration_adds_the_column_and_can_be_undone(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "head")
    command.downgrade(alembic_config(url), "0012")
    engine = create_engine(url)
    with engine.connect() as c:
        columns = [row[1] for row in c.execute(text("PRAGMA table_info(requirements)"))]
    engine.dispose()
    assert "external_ref" not in columns
