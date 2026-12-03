"""Tests for /api/projects/{id}/features and choosing features for a file (chunk 13 step 2)."""

from sqlmodel import select

from backend.app.ai.fake import FakeProvider
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.models.requirement import Requirement

from .test_scenarios_api import ANALYSIS


def new_project(client, name="Apex"):
    return client.post("/api/projects", json={"name": name}).json()["id"]


def url(pid, suffix=""):
    return f"/api/projects/{pid}/features{suffix}"


def names(client, pid):
    return [f["name"] for f in client.get(url(pid)).json()]


def add(client, pid, name):
    response = client.post(url(pid), json={"name": name})
    assert response.status_code == 201
    return response.json()["id"]


def upload(client, pid, name="req.txt", feature_ids=None):
    data = {"feature_ids": [str(i) for i in feature_ids]} if feature_ids else None
    return client.post(
        f"/api/projects/{pid}/files", files={"file": (name, b"CHK-01 As a shopper", "text/plain")}, data=data
    )


def test_a_new_project_lists_general(client):
    pid = new_project(client)
    (general,) = client.get(url(pid)).json()
    assert general["name"] == "General"
    assert (general["file_count"], general["requirement_count"]) == (0, 0)


def test_add_a_feature_goes_last_and_trims_the_name(client):
    pid = new_project(client)
    response = client.post(url(pid), json={"name": "  Payment  "})
    assert response.status_code == 201
    assert response.json()["position"] == 1
    assert names(client, pid) == ["General", "Payment"]


def test_names_must_be_unique_ignoring_case_and_not_blank(client):
    pid = new_project(client)
    assert client.post(url(pid), json={"name": "general"}).status_code == 409
    assert client.post(url(pid), json={"name": "   "}).status_code == 422
    assert client.post(url(pid), json={"name": "x" * 81}).status_code == 422
    # the same name is fine in another project
    other = new_project(client, "Other")
    assert client.post(url(other), json={"name": "Payment"}).status_code == 201


def test_rename_a_feature(client):
    pid = new_project(client)
    login = add(client, pid, "Login")
    assert client.patch(url(pid, f"/{login}"), json={"name": "Sign in"}).json()["name"] == "Sign in"
    assert client.patch(url(pid, f"/{login}"), json={"name": "SIGN IN"}).status_code == 200  # only the case changes
    assert client.patch(url(pid, f"/{login}"), json={"name": "general"}).status_code == 409


def test_reorder_features(client):
    pid = new_project(client)
    ids = [f["id"] for f in client.get(url(pid)).json()]
    login, pay = add(client, pid, "Login"), add(client, pid, "Payment")
    response = client.put(url(pid, "/order"), json={"ids": [pay, ids[0], login]})
    assert [f["name"] for f in response.json()] == ["Payment", "General", "Login"]
    assert names(client, pid) == ["Payment", "General", "Login"]


def test_reorder_needs_exactly_the_projects_features(client):
    pid = new_project(client)
    login = add(client, pid, "Login")
    general = client.get(url(pid)).json()[0]["id"]
    other_project_feature = client.get(url(new_project(client, "Other"))).json()[0]["id"]
    for ids in ([general], [general, general, login], [general, login, other_project_feature], []):
        assert client.put(url(pid, "/order"), json={"ids": ids}).status_code == 422
    assert names(client, pid) == ["General", "Login"]


def test_delete_moves_requirements_and_files_to_the_first_remaining_feature(client, monkeypatch):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=ANALYSIS))
    pid = new_project(client)
    general = client.get(url(pid)).json()[0]["id"]
    login = add(client, pid, "Login")
    only_login = upload(client, pid, "login.txt", [login]).json()["id"]
    both = upload(client, pid, "both.txt", [general, login]).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    session = next(app.dependency_overrides[get_session]())
    for requirement in session.exec(select(Requirement).where(Requirement.project_id == pid)):
        requirement.feature_id = login
    session.commit()

    assert client.delete(url(pid, f"/{login}")).status_code == 204

    (remaining,) = client.get(url(pid)).json()
    assert remaining["id"] == general
    assert remaining["requirement_count"] == 2
    assert remaining["file_count"] == 2
    files = {f["id"]: f["feature_ids"] for f in client.get(f"/api/projects/{pid}/files").json()}
    assert files == {only_login: [general], both: [general]}


def test_the_last_feature_cannot_be_deleted(client):
    pid = new_project(client)
    (general,) = client.get(url(pid)).json()
    assert client.delete(url(pid, f"/{general['id']}")).status_code == 409
    assert names(client, pid) == ["General"]


def test_unknown_project_or_feature_is_404_and_other_projects_features_are_hidden(client):
    pid = new_project(client)
    foreign = client.get(url(new_project(client, "Other"))).json()[0]["id"]
    assert client.get(url(999)).status_code == 404
    assert client.post(url(999), json={"name": "x"}).status_code == 404
    assert client.put(url(999, "/order"), json={"ids": []}).status_code == 404
    assert client.patch(url(pid, "/999"), json={"name": "x"}).status_code == 404
    assert client.patch(url(pid, f"/{foreign}"), json={"name": "x"}).status_code == 404
    assert client.delete(url(pid, f"/{foreign}")).status_code == 404
    assert client.delete(url(pid, "/0")).status_code == 422


def test_counts_follow_the_links(client):
    pid = new_project(client)
    general = client.get(url(pid)).json()[0]["id"]
    login = add(client, pid, "Login")
    upload(client, pid, "a.txt")
    upload(client, pid, "b.txt", [general, login])
    counts = {f["name"]: f["file_count"] for f in client.get(url(pid)).json()}
    assert counts == {"General": 2, "Login": 1}


def test_upload_with_chosen_features(client):
    pid = new_project(client)
    login, pay = add(client, pid, "Login"), add(client, pid, "Payment")
    response = upload(client, pid, "spec.txt", [pay, login, pay])  # a repeat is ignored
    assert response.status_code == 201
    assert response.json()["feature_ids"] == sorted([login, pay])
    assert client.get(f"/api/projects/{pid}/files").json()[0]["feature_ids"] == sorted([login, pay])


def test_upload_without_features_uses_the_default_and_a_replace_keeps_the_old_ones(client):
    pid = new_project(client)
    general = client.get(url(pid)).json()[0]["id"]
    login = add(client, pid, "Login")
    assert upload(client, pid, "spec.txt").json()["feature_ids"] == [general]
    client.put(
        f"/api/projects/{pid}/files/{client.get(f'/api/projects/{pid}/files').json()[0]['id']}/features",
        json={"feature_ids": [login]},
    )
    assert upload(client, pid, "SPEC.txt").json()["feature_ids"] == [login]  # replaced, same features
    assert upload(client, pid, "spec.txt", [general]).json()["feature_ids"] == [general]  # replaced, new choice
    assert len(client.get(f"/api/projects/{pid}/files").json()) == 1


def test_upload_with_a_wrong_feature_stores_nothing(client, temp_upload_folder):
    pid = new_project(client)
    foreign = client.get(url(new_project(client, "Other"))).json()[0]["id"]
    for bad in (foreign, 9999):
        assert upload(client, pid, "spec.txt", [bad]).status_code == 422
    assert client.get(f"/api/projects/{pid}/files").json() == []
    assert not list(temp_upload_folder.rglob("*.txt")) and not list(temp_upload_folder.rglob("*.bin"))


def test_change_the_features_of_a_file(client):
    pid = new_project(client)
    general = client.get(url(pid)).json()[0]["id"]
    login = add(client, pid, "Login")
    file_id = upload(client, pid).json()["id"]
    path = f"/api/projects/{pid}/files/{file_id}/features"
    assert client.put(path, json={"feature_ids": [login, general]}).json()["feature_ids"] == [general, login]
    assert client.put(path, json={"feature_ids": [login]}).json()["feature_ids"] == [login]
    assert client.put(path, json={"feature_ids": []}).status_code == 422  # a file covers at least one feature
    assert client.put(path, json={"feature_ids": [9999]}).status_code == 422
    assert client.get(f"/api/projects/{pid}/files").json()[0]["feature_ids"] == [login]
    assert client.put(f"/api/projects/{pid}/files/999/features", json={"feature_ids": [login]}).status_code == 404
