"""Tests for the requirement file API (/api/projects/{id}/files)."""

import pytest

from backend.app.core.config import MAX_UPLOAD_BYTES


@pytest.fixture
def project(client):
    return client.post("/api/projects", json={"name": "Apex Checkout"}).json()["id"]


def upload(client, project_id, name="req.txt", data=b"CHK-01 As a shopper", content_type="text/plain"):
    return client.post(f"/api/projects/{project_id}/files", files={"file": (name, data, content_type)})


def test_upload_txt_and_read_its_text(client, project):
    response = upload(client, project)
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "req.txt"
    assert body["file_type"] == "TXT"
    assert body["status"] == "Ready"
    assert "extracted_text" not in body and "stored_name" not in body  # internal fields stay hidden
    text = client.get(f"/api/projects/{project}/files/{body['id']}/text").json()
    assert text["text"] == "CHK-01 As a shopper"


def test_list_files(client, project):
    upload(client, project, name="a.txt")
    upload(client, project, name="b.txt")
    names = [f["filename"] for f in client.get(f"/api/projects/{project}/files").json()]
    assert names == ["a.txt", "b.txt"]


def test_same_name_replaces_the_old_file(client, project, temp_upload_folder):
    upload(client, project, name="req.txt", data=b"old")
    upload(client, project, name="REQ.txt", data=b"new")
    files = client.get(f"/api/projects/{project}/files").json()
    assert len(files) == 1
    assert client.get(f"/api/projects/{project}/files/{files[0]['id']}/text").json()["text"] == "new"
    assert len(list((temp_upload_folder / str(project)).iterdir())) == 1  # old file removed from disk


@pytest.mark.parametrize(
    "name, data, code",
    [
        ("sheet.xlsx", b"data", 415),
        ("req.txt", b"", 422),
        ("fake.pdf", b"just text", 422),
    ],
)
def test_bad_uploads_are_rejected(client, project, name, data, code):
    response = upload(client, project, name=name, data=data)
    assert response.status_code == code
    assert client.get(f"/api/projects/{project}/files").json() == []


def test_file_over_20mb_is_413(client, project):
    response = upload(client, project, data=b"x" * (MAX_UPLOAD_BYTES + 1))
    assert response.status_code == 413
    assert "over 20 MB" in response.json()["detail"]


def test_unreadable_file_is_stored_as_failed(client, project):
    response = upload(client, project, name="broken.pdf", data=b"%PDF-1.4 not really a pdf")
    assert response.status_code == 201
    assert response.json()["status"] == "Failed"


def test_upload_to_missing_project_is_404(client):
    assert upload(client, 999).status_code == 404


def test_huge_project_id_is_422_not_500(client):
    assert client.get(f"/api/projects/{2**70}/files").status_code == 422


def test_file_of_another_project_is_404(client, project):
    other = client.post("/api/projects", json={"name": "Beta"}).json()["id"]
    file_id = upload(client, project).json()["id"]
    assert client.get(f"/api/projects/{other}/files/{file_id}/text").status_code == 404
    assert client.delete(f"/api/projects/{other}/files/{file_id}").status_code == 404


def test_delete_file(client, project, temp_upload_folder):
    file_id = upload(client, project).json()["id"]
    assert client.delete(f"/api/projects/{project}/files/{file_id}").status_code == 204
    assert client.get(f"/api/projects/{project}/files").json() == []
    assert list((temp_upload_folder / str(project)).iterdir()) == []
    assert client.delete(f"/api/projects/{project}/files/{file_id}").status_code == 404


def test_deleting_a_project_removes_its_files(client, project, temp_upload_folder):
    upload(client, project)
    assert client.delete(f"/api/projects/{project}").status_code == 204
    assert not (temp_upload_folder / str(project)).exists()
    new_project = client.post("/api/projects", json={"name": "New"}).json()["id"]
    assert client.get(f"/api/projects/{new_project}/files").json() == []  # nothing leaks to a reused id
