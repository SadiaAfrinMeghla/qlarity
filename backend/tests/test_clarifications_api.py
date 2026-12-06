"""Tests for requirements, clarification answers and approval. A fake provider stands in for the real AI."""

import pytest

from backend.app.ai.fake import FakeProvider

AI_ANSWER = {
    "objective": "Checkout",
    "summary": "Small",
    "functions": ["Cart"],
    "requirements": [
        {
            "key": "R1",
            "module": "Cart",
            "title": "Add to cart",
            "description": "",
            "type": "Functional",
            "status": "Confirmed",
            "source": "req.txt",
        },
        {
            "key": "R2",
            "module": "Pay",
            "title": "Payment methods",
            "description": "",
            "type": "Functional",
            "status": "Needs clarification",
            "source": "req.txt",
        },
    ],
    "missing": [],
    "vague": [],
    "conflicts": [],
    "edge_cases": [],
    "questions": [
        {"requirement_key": "R2", "question": "Which cards?", "reason": "Missing.", "suggested_answer": "Visa"},
        {"requirement_key": "", "question": "Which browsers?", "reason": "Missing.", "suggested_answer": "Chrome"},
    ],
}


@pytest.fixture
def project(client, monkeypatch):
    """A project that has been analysed: 2 requirements and 2 open questions."""
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=AI_ANSWER))
    pid = client.post("/api/projects", json={"name": "Apex"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "CHK-01 Add to cart"})
    return pid


def answer(client, pid, code, text="Visa and Mastercard"):
    return client.put(f"/api/projects/{pid}/questions/{code}/answer", json={"answer": text})


def test_lists_requirements_and_questions(client, project):
    reqs = client.get(f"/api/projects/{project}/requirements").json()
    assert [(r["code"], r["origin"]) for r in reqs] == [("REQ-001", "AI"), ("REQ-002", "AI")]
    questions = client.get(f"/api/projects/{project}/questions").json()
    assert [(q["code"], q["requirement_code"], q["status"]) for q in questions] == [
        ("Q-01", "REQ-002", "Open"),
        ("Q-02", "—", "Open"),
    ]


def test_answer_a_question(client, project):
    response = answer(client, project, "Q-01", "  Visa  ")
    assert response.status_code == 200
    body = response.json()
    assert (body["answer"], body["status"]) == ("Visa", "Answered")
    assert body["answered_at"] is not None


def test_question_code_is_not_case_sensitive(client, project):
    assert answer(client, project, "q-01").status_code == 200


@pytest.mark.parametrize("text", ["", "   "])
def test_blank_answer_is_422(client, project, text):
    assert answer(client, project, "Q-01", text).status_code == 422


def test_reopen_a_question_keeps_the_text(client, project):
    answer(client, project, "Q-01", "Visa")
    body = client.post(f"/api/projects/{project}/questions/Q-01/reopen").json()
    assert (body["answer"], body["status"], body["answered_at"]) == ("Visa", "Open", None)


def test_unknown_question_and_project_are_404(client, project):
    assert answer(client, project, "Q-99").status_code == 404
    assert client.get("/api/projects/999/questions").status_code == 404
    assert client.get("/api/projects/999/requirements/approval").status_code == 404


def test_approval_is_blocked_until_every_question_is_answered(client, project):
    status = client.get(f"/api/projects/{project}/requirements/approval").json()
    (feature,) = status.pop("features")  # one row per feature; see test_feature_approvals.py
    assert (feature["name"], feature["open_questions"], feature["can_approve"]) == ("General", 2, False)
    assert status == {
        "approved": False,
        "approved_at": None,
        "requirements": 2,
        "open_questions": 2,
        "can_approve": False,
        "reason": "2 clarification questions are still open. Answer every question before approving.",
    }
    blocked = client.post(f"/api/projects/{project}/requirements/approval")
    assert blocked.status_code == 409
    assert "still open" in blocked.json()["detail"]

    answer(client, project, "Q-01")
    assert (
        "1 clarification question is still open"
        in client.get(f"/api/projects/{project}/requirements/approval").json()["reason"]
    )
    answer(client, project, "Q-02", "Chrome and Safari")
    approved = client.post(f"/api/projects/{project}/requirements/approval")
    assert approved.status_code == 200
    assert approved.json()["approved"] is True and approved.json()["approved_at"] is not None


def test_cannot_approve_twice_or_without_an_analysis(client, project):
    answer(client, project, "Q-01")
    answer(client, project, "Q-02")
    client.post(f"/api/projects/{project}/requirements/approval")
    again = client.post(f"/api/projects/{project}/requirements/approval")
    assert again.status_code == 409 and "already approved" in again.json()["detail"]

    empty = client.post("/api/projects", json={"name": "Empty"}).json()["id"]
    none = client.post(f"/api/projects/{empty}/requirements/approval")
    assert none.status_code == 409 and "Requirement Analysis first" in none.json()["detail"]


def test_changing_an_answer_after_approval_clears_it(client, project):
    answer(client, project, "Q-01")
    answer(client, project, "Q-02")
    client.post(f"/api/projects/{project}/requirements/approval")
    answer(client, project, "Q-01", "Visa only")
    assert client.get(f"/api/projects/{project}/requirements/approval").json()["approved"] is False


def test_reopen_approved_requirements(client, project):
    answer(client, project, "Q-01")
    answer(client, project, "Q-02")
    client.post(f"/api/projects/{project}/requirements/approval")
    reopened = client.delete(f"/api/projects/{project}/requirements/approval")
    assert reopened.status_code == 200 and reopened.json()["approved"] is False
    again = client.delete(f"/api/projects/{project}/requirements/approval")
    assert again.status_code == 409


def test_project_with_no_questions_can_be_approved_straight_away(client, monkeypatch):
    clear = {**AI_ANSWER, "requirements": AI_ANSWER["requirements"][:1], "questions": []}
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=clear))
    pid = client.post("/api/projects", json={"name": "Clear"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "x"})
    assert client.post(f"/api/projects/{pid}/requirements/approval").status_code == 200


def approve_all(client, pid):
    answer(client, pid, "Q-01")
    answer(client, pid, "Q-02")
    return client.post(f"/api/projects/{pid}/requirements/approval")


def test_approving_confirms_requirements_whose_question_is_answered(client, project):
    approve_all(client, project)
    statuses = {r["code"]: r["status"] for r in client.get(f"/api/projects/{project}/requirements").json()}
    assert statuses == {"REQ-001": "Confirmed", "REQ-002": "Confirmed"}


def test_add_a_requirement_by_hand(client, project):
    response = client.post(f"/api/projects/{project}/requirements", json={"title": "  Logout  ", "module": "Auth"})
    assert response.status_code == 201
    body = response.json()
    assert (body["code"], body["title"], body["origin"], body["source"]) == (
        "REQ-003",
        "Logout",
        "Manual",
        "Manual entry",
    )


@pytest.mark.parametrize("body", [{"title": ""}, {"title": "X", "type": "Sometimes"}, {"title": "X", "status": "Done"}])
def test_invalid_requirement_is_422(client, project, body):
    assert client.post(f"/api/projects/{project}/requirements", json=body).status_code == 422


def test_edit_a_requirement(client, project):
    response = client.patch(f"/api/projects/{project}/requirements/req-002", json={"status": "Vague"})
    assert response.status_code == 200
    assert (response.json()["status"], response.json()["title"]) == ("Vague", "Payment methods")


def test_delete_a_requirement(client, project):
    assert client.delete(f"/api/projects/{project}/requirements/REQ-001").status_code == 204
    assert [r["code"] for r in client.get(f"/api/projects/{project}/requirements").json()] == ["REQ-002"]
    assert client.delete(f"/api/projects/{project}/requirements/REQ-001").status_code == 404


def test_requirement_changes_clear_approval(client, project):
    approve_all(client, project)
    client.post(f"/api/projects/{project}/requirements", json={"title": "Logout"})
    assert client.get(f"/api/projects/{project}/requirements/approval").json()["approved"] is False


def test_saving_an_unchanged_requirement_keeps_approval(client, project):
    approve_all(client, project)
    client.patch(f"/api/projects/{project}/requirements/REQ-001", json={"title": "Add to cart"})
    assert client.get(f"/api/projects/{project}/requirements/approval").json()["approved"] is True


def test_manual_requirement_survives_a_new_analysis(client, project):
    client.post(f"/api/projects/{project}/requirements", json={"title": "Logout"})
    client.post(f"/api/projects/{project}/analysis", json={"pasted_text": "again"})
    titles = [r["title"] for r in client.get(f"/api/projects/{project}/requirements").json()]
    assert "Logout" in titles


def test_manual_requirement_can_be_an_assumption(client, project):
    response = client.post(
        f"/api/projects/{project}/requirements", json={"title": "Guest checkout", "status": "Assumption"}
    )
    assert response.status_code == 201 and response.json()["status"] == "Assumption"


def test_requirements_include_their_quote(client, project):
    assert all("quote" in r for r in client.get(f"/api/projects/{project}/requirements").json())
