"""Tests for the Project API (/api/projects)."""

from datetime import UTC

import pytest


def create(api, **fields):
    """Helper: create a project, with a default name."""
    return api.post("/api/projects", json={"name": "Apex Checkout", **fields})


def test_list_is_empty_at_start(client):
    response = client.get("/api/projects")
    assert response.status_code == 200
    assert response.json() == []


def test_create_project(client):
    response = create(client, description="Checkout flow QA")
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["name"] == "Apex Checkout"
    assert body["description"] == "Checkout flow QA"
    assert body["status"] == "Not Started"


def test_create_trims_the_name(client):
    response = create(client, name="  Apex Checkout  ")
    assert response.status_code == 201
    assert response.json()["name"] == "Apex Checkout"


def test_duplicate_name_is_409_ignoring_case(client):
    create(client)
    assert create(client).status_code == 409
    assert create(client, name="apex checkout").status_code == 409


def test_blank_name_is_422(client):
    assert create(client, name="   ").status_code == 422


def test_get_one_and_missing(client):
    create(client)
    assert client.get("/api/projects/1").status_code == 200
    assert client.get("/api/projects/999").status_code == 404


def test_edit_changes_only_the_fields_sent(client):
    create(client, description="Original")
    response = client.patch("/api/projects/1", json={"status": "In Progress"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "In Progress"
    assert body["name"] == "Apex Checkout"
    assert body["description"] == "Original"


def test_edit_name_to_another_projects_name_is_409(client):
    create(client)
    create(client, name="Beta App")
    response = client.patch("/api/projects/2", json={"name": "APEX CHECKOUT"})
    assert response.status_code == 409


def test_edit_keeping_own_name_is_allowed(client):
    create(client)
    response = client.patch("/api/projects/1", json={"name": "Apex Checkout"})
    assert response.status_code == 200


@pytest.mark.parametrize("field", ["name", "status", "description", "client", "project_type"])
def test_null_on_required_fields_is_422_not_500(client, field):
    create(client)
    response = client.patch("/api/projects/1", json={field: None})
    assert response.status_code == 422


def test_text_fields_are_cleared_with_empty_string(client):
    create(client, description="Something")
    response = client.patch("/api/projects/1", json={"description": ""})
    assert response.status_code == 200
    assert response.json()["description"] == ""


def test_start_date_can_be_cleared_with_null(client):
    create(client, start_date="2026-01-15")
    response = client.patch("/api/projects/1", json={"start_date": None})
    assert response.status_code == 200
    assert response.json()["start_date"] is None


def test_edit_missing_project_is_404(client):
    assert client.patch("/api/projects/999", json={"status": "On Hold"}).status_code == 404


def test_delete_then_gone(client):
    create(client)
    assert client.delete("/api/projects/1").status_code == 204
    assert client.get("/api/projects/1").status_code == 404
    assert client.delete("/api/projects/1").status_code == 404


def test_duplicate_that_slips_past_the_check_is_409_not_500(client, monkeypatch):
    """Two saves at the same moment can both pass the name check; the database's unique rule must still give 409."""
    from backend.app.services import projects as service

    create(client)
    monkeypatch.setattr(service, "_check_name_free", lambda *a, **k: None)
    assert create(client).status_code == 409
    assert len(client.get("/api/projects").json()) == 1


# ---------- Bugs found in the QA pass ----------


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_id_too_big_for_the_database_is_422_not_500(client, method):
    """BUG-1: an id beyond SQLite's 64-bit range used to crash with 500."""
    kwargs = {"json": {"status": "On Hold"}} if method == "patch" else {}
    response = getattr(client, method)("/api/projects/99999999999999999999", **kwargs)
    assert response.status_code == 422


@pytest.mark.parametrize("first, second", [("Ärger", "ärger"), ("ÉCOLE", "école"), ("Straße", "STRASSE")])
def test_duplicate_names_ignore_case_beyond_a_to_z(client, first, second):
    """BUG-2: SQLite lower() only folds A-Z, so non-English duplicates used to slip through."""
    assert create(client, name=first).status_code == 201
    assert create(client, name=second).status_code == 409


def test_rename_to_non_english_duplicate_is_409(client):
    create(client, name="Ärger")
    create(client, name="Beta")
    assert client.patch("/api/projects/2", json={"name": "ÄRGER"}).status_code == 409


@pytest.mark.parametrize("name", ["\u200b", "\u200b \u200c", "\ufeff", "\u2060\u200d"])
def test_invisible_only_name_is_422(client, name):
    """BUG-3: a name made only of zero-width characters looked blank but was accepted."""
    assert create(client, name=name).status_code == 422


def test_invisible_characters_are_removed_from_a_real_name(client):
    response = create(client, name="\u200bApex\u200b Checkout")
    assert response.status_code == 201
    assert response.json()["name"] == "Apex Checkout"


def test_edit_that_changes_nothing_keeps_updated_at(client):
    """BUG-4: PATCH {} (or re-saving unchanged values) used to move updated_at."""
    before = create(client, description="Same").json()["updated_at"]
    assert client.patch("/api/projects/1", json={}).json()["updated_at"] == before
    same = {"name": "Apex Checkout", "description": "Same", "status": "Not Started"}
    assert client.patch("/api/projects/1", json=same).json()["updated_at"] == before


def test_edit_that_changes_something_moves_updated_at(client, monkeypatch):
    # Pin the clock: on Windows two quick calls can return the same time, which made this test flaky.
    from datetime import datetime

    from backend.app.services import projects as service

    create(client)
    monkeypatch.setattr(service, "utc_now", lambda: datetime(2030, 1, 1, tzinfo=UTC))
    after = client.patch("/api/projects/1", json={"client": "Acme"}).json()["updated_at"]
    assert after.startswith("2030-01-01")
