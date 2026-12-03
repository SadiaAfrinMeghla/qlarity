"""Tests for features (chunk 13 step 1): the "General" default, and moving existing data into it."""

from alembic import command
from sqlalchemy import create_engine, text
from sqlmodel import select

from backend.app.ai.fake import FakeProvider
from backend.app.db.migrate import alembic_config
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.models.feature import Feature, FileFeature
from backend.app.models.requirement import Requirement

from .test_scenarios_api import ANALYSIS


def db():
    """The test database the client is using."""
    return next(app.dependency_overrides[get_session]())


def new_project(client, name="Apex"):
    return client.post("/api/projects", json={"name": name}).json()["id"]


def upload(client, pid, name="req.txt", data=b"CHK-01 As a shopper"):
    return client.post(f"/api/projects/{pid}/files", files={"file": (name, data, "text/plain")}).json()["id"]


def features_of(session, pid):
    return [f.name for f in session.exec(select(Feature).where(Feature.project_id == pid)).all()]


def links(session):
    return sorted((link.file_id, link.feature_id) for link in session.exec(select(FileFeature)).all())


def test_a_new_project_starts_with_the_general_feature(client):
    pid = new_project(client)
    assert features_of(db(), pid) == ["General"]


def test_an_uploaded_file_goes_into_the_default_feature(client):
    pid = new_project(client)
    file_id = upload(client, pid)
    session = db()
    general = session.exec(select(Feature).where(Feature.project_id == pid)).one()
    assert links(session) == [(file_id, general.id)]


def test_a_replaced_file_keeps_the_features_of_the_old_one(client):
    pid = new_project(client)
    old_id = upload(client, pid, "spec.txt")
    session = db()
    payment = Feature(project_id=pid, name="Payment", position=1)
    session.add(payment)
    session.flush()
    assert len(links(session)) == 1  # the General link made by the upload
    session.add(FileFeature(file_id=old_id, feature_id=payment.id))
    session.commit()

    new_id = upload(client, pid, "SPEC.txt", b"CHK-02 A newer version")
    session = db()
    feature_ids = sorted(f.id for f in session.exec(select(Feature).where(Feature.project_id == pid)).all())
    assert links(session) == [(new_id, feature_ids[0]), (new_id, feature_ids[1])]


def test_requirements_go_into_the_default_feature(client, monkeypatch):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=ANALYSIS))
    pid = new_project(client)
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    client.post(f"/api/projects/{pid}/requirements", json={"title": "Logout"})
    session = db()
    general = session.exec(select(Feature).where(Feature.project_id == pid)).one()
    requirements = session.exec(select(Requirement).where(Requirement.project_id == pid)).all()
    assert len(requirements) == 3
    assert {r.feature_id for r in requirements} == {general.id}


def test_the_default_feature_is_recreated_if_missing(client):
    pid = new_project(client)
    session = db()
    session.delete(session.exec(select(Feature).where(Feature.project_id == pid)).one())
    session.commit()
    upload(client, pid)
    assert features_of(db(), pid) == ["General"]


def test_deleting_a_project_deletes_its_features_and_links(client):
    pid = new_project(client)
    upload(client, pid)
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    session = db()
    assert features_of(session, pid) == []
    assert links(session) == []


# ---- the migration ----


def old_database_with_data(tmp_path):
    """A database at migration 0006 (before features) holding two projects, a file and a requirement."""
    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "0006")
    engine = create_engine(url)
    with engine.begin() as connection:
        for name in ("alpha", "beta"):
            connection.execute(
                text(
                    "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at) "
                    "VALUES (:name, '', '', 'Web application', 'NOT_STARTED', '2026-12-01', '2026-12-01')"
                ),
                {"name": name},
            )
        connection.execute(
            text(
                "INSERT INTO requirement_files (project_id, filename, file_type, size_bytes, stored_name, "
                "extracted_text, status, created_at) VALUES (1, 'a.txt', 'TXT', 3, 'x.txt', 'abc', 'READY', "
                "'2026-12-01')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO requirements (project_id, code, module, title, description, type, status, source, "
                "quote, origin, created_at) VALUES (1, 'REQ-001', 'Cart', 'Add to cart', '', 'Functional', "
                "'Confirmed', '', '', 'AI', '2026-12-01')"
            )
        )
    engine.dispose()
    return url


def test_the_migration_moves_existing_data_into_general(tmp_path):
    url = old_database_with_data(tmp_path)
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    with engine.connect() as connection:
        features = connection.execute(text("SELECT id, project_id, name FROM features ORDER BY id")).all()
        file_links = connection.execute(text("SELECT file_id, feature_id FROM file_features")).all()
        requirement = connection.execute(text("SELECT feature_id FROM requirements")).scalar()
    engine.dispose()
    assert [(f.project_id, f.name) for f in features] == [(1, "General"), (2, "General")]
    assert file_links == [(1, features[0].id)]
    assert requirement == features[0].id


def test_the_migration_can_be_undone(tmp_path):
    url = old_database_with_data(tmp_path)
    config = alembic_config(url)
    command.upgrade(config, "head")
    command.downgrade(config, "0006")
    engine = create_engine(url)
    with engine.connect() as connection:
        tables = {row[0] for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))}
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(requirements)"))}
        kept = connection.execute(text("SELECT code FROM requirements")).scalars().all()
    engine.dispose()
    assert "features" not in tables and "file_features" not in tables
    assert "feature_id" not in columns
    assert kept == ["REQ-001"]
