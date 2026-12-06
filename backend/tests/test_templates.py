"""Templates (shared guidance for the AI) and the notes and template an analysis is run with."""

from alembic import command
from sqlalchemy import create_engine, text

from backend.app.agents import requirement_analysis
from backend.app.ai.fake import FakeProvider
from backend.app.db.migrate import alembic_config

from .test_analysis_scope import answer, requirement
from .test_features_api import new_project, upload


def make(client, name="Security first", instructions="Look hard at login and passwords."):
    return client.post("/api/templates", json={"kind": "analysis", "name": name, "instructions": instructions})


def test_create_list_change_and_delete(client):
    created = make(client)
    assert created.status_code == 201
    body = created.json()
    assert (body["kind"], body["name"], body["instructions"]) == ("analysis", "Security first", body["instructions"])
    assert [t["name"] for t in client.get("/api/templates").json()] == ["Security first"]

    changed = client.patch(f"/api/templates/{body['id']}", json={"name": "Security", "instructions": "Be strict."})
    assert (changed.json()["name"], changed.json()["instructions"]) == ("Security", "Be strict.")
    assert client.delete(f"/api/templates/{body['id']}").status_code == 204
    assert client.get("/api/templates").json() == []
    assert client.delete(f"/api/templates/{body['id']}").status_code == 404
    assert client.patch(f"/api/templates/{body['id']}", json={"name": "x"}).status_code == 404


def test_names_are_unique_ignoring_case_and_cannot_be_blank(client):
    make(client)
    assert make(client, name="SECURITY FIRST").status_code == 409
    other = make(client, name="Performance").json()["id"]
    assert client.patch(f"/api/templates/{other}", json={"name": "security first"}).status_code == 409
    assert client.patch(f"/api/templates/{other}", json={"name": "PERFORMANCE"}).status_code == 200  # its own name
    assert make(client, name="   ").status_code == 422
    assert make(client, name="x" * 81).status_code == 422
    assert make(client, instructions="x" * 4001).status_code == 422
    assert client.post("/api/templates", json={"kind": "plan", "name": "n"}).status_code == 422


def test_the_filter_by_kind(client):
    make(client)
    assert len(client.get("/api/templates?kind=analysis").json()) == 1
    assert client.get("/api/templates?kind=plan").status_code == 422


def test_guidance_goes_to_the_ai_but_not_into_the_requirement_text(client, monkeypatch):
    pid = new_project(client)
    upload(client, pid, "login.txt")
    fake = FakeProvider(answer=answer([requirement("A", "Sign in", "login.txt")]))
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: fake)
    template = make(client).json()
    response = client.post(
        f"/api/projects/{pid}/analysis", json={"template_id": template["id"], "notes": "Release 2 only."}
    )
    assert response.status_code == 201
    body = response.json()
    assert (body["notes"], body["template_name"]) == ("Release 2 only.", "Security first")
    call = fake.calls[0]
    assert "Look hard at login" in call["instructions"] and "Release 2 only." in call["instructions"]
    assert "Look hard" not in call["content"]
    assert call["instructions"].startswith(requirement_analysis.INSTRUCTIONS)  # the rules come first, unchanged


def test_without_a_template_or_notes_the_instructions_are_unchanged(client, monkeypatch):
    pid = new_project(client)
    upload(client, pid, "login.txt")
    fake = FakeProvider(answer=answer([requirement("A", "Sign in", "login.txt")]))
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: fake)
    body = client.post(f"/api/projects/{pid}/analysis", json={}).json()
    assert fake.calls[0]["instructions"] == requirement_analysis.INSTRUCTIONS
    assert (body["notes"], body["template_name"]) == ("", "")


def test_an_unknown_template_is_refused_before_the_ai_is_called(client, monkeypatch):
    pid = new_project(client)
    upload(client, pid, "login.txt")
    fake = FakeProvider(answer=answer([requirement("A", "Sign in", "login.txt")]))
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: fake)
    response = client.post(f"/api/projects/{pid}/analysis", json={"template_id": 999})
    assert response.status_code == 422 and fake.calls == []


def test_an_analysis_keeps_the_template_name_after_the_template_is_deleted(client, monkeypatch):
    pid = new_project(client)
    upload(client, pid, "login.txt")
    monkeypatch.setattr(
        "backend.app.api.analysis.get_provider",
        lambda **kwargs: FakeProvider(answer=answer([requirement("A", "Sign in", "login.txt")])),
    )
    template = make(client).json()
    client.post(f"/api/projects/{pid}/analysis", json={"template_id": template["id"]})
    client.delete(f"/api/templates/{template['id']}")
    assert client.get(f"/api/projects/{pid}/analysis").json()["template_name"] == "Security first"


def test_the_notes_have_a_length_limit(client):
    pid = new_project(client)
    assert client.post(f"/api/projects/{pid}/analysis", json={"notes": "x" * 4001}).status_code == 422


def test_the_migration_adds_the_table_and_columns_and_can_be_undone(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "0011")
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    with engine.begin() as c:
        c.execute(text("INSERT INTO templates (kind, name, instructions, created_at, updated_at) "
                       "VALUES ('analysis', 'a', '', '2026-12-01', '2026-12-01')"))  # fmt: skip
    engine.dispose()
    command.downgrade(alembic_config(url), "0011")
    engine = create_engine(url)
    with engine.connect() as c:
        columns = [row[1] for row in c.execute(text("PRAGMA table_info(analyses)"))]
        tables = c.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars().all()
    engine.dispose()
    assert "notes" not in columns and "templates" not in tables
