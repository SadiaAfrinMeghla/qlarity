"""Analysis per feature: only the chosen features' files are read and only their requirements change."""

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from backend.app.ai.fake import FakeProvider
from backend.app.db.migrate import alembic_config

from .test_features_api import add, new_project, upload


def requirement(key, title, source):
    return {"key": key, "module": "M", "title": title, "description": "", "type": "Functional",
            "status": "Needs clarification", "source": source, "quote": ""}  # fmt: skip


def answer(requirements, questions=()):
    return {
        "objective": "x", "functions": [], "summary": "", "requirements": requirements,
        "missing": [], "vague": [], "conflicts": [], "edge_cases": [], "questions": list(questions),
    }  # fmt: skip


def question(key, text_):
    return {"requirement_key": key, "question": text_, "reason": "", "suggested_answer": ""}


@pytest.fixture
def use(monkeypatch):
    """Make the next analyses return the given answers, in order. Returns the fake so tests can see its calls."""

    def _use(*answers):
        fake = FakeProvider(answers=list(answers))
        monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: fake)
        return fake

    return _use


@pytest.fixture
def shop(client):
    """A project with Login and Payment features, one file each."""
    pid = new_project(client)
    login, payment = add(client, pid, "Login"), add(client, pid, "Payment")
    upload(client, pid, "login.txt", [login])
    upload(client, pid, "pay.txt", [payment])
    return pid, login, payment


def analyse(client, pid, feature_ids=None):
    return client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "", "feature_ids": feature_ids or []})


def requirements(client, pid):
    return {r["code"]: r for r in client.get(f"/api/projects/{pid}/requirements").json()}


def test_a_scoped_analysis_reads_only_that_features_files(client, shop, use):
    pid, login, _ = shop
    fake = use(answer([requirement("A", "Sign in", "login.txt")]))
    response = analyse(client, pid, [login])
    assert response.status_code == 201 and response.json()["feature_ids"] == [login]
    sent = fake.calls[0]["content"]
    assert "login.txt" in sent and "pay.txt" not in sent


def test_requirements_go_to_the_feature_of_their_source_file(client, shop, use):
    pid, login, payment = shop
    use(answer([requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt")]))
    analyse(client, pid)  # the whole project
    found = requirements(client, pid)
    assert (found["REQ-001"]["feature_id"], found["REQ-002"]["feature_id"]) == (login, payment)


def test_a_scoped_rerun_leaves_other_features_alone_and_keeps_their_codes(client, shop, use):
    pid, login, payment = shop
    first = answer(
        [requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt")],
        [question("A", "Which provider?"), question("B", "Which cards?")],
    )
    second = answer([requirement("A", "Sign in", "login.txt"), requirement("B", "Remember me", "login.txt")],
                    [question("A", "Which provider?"), question("B", "How long?")])  # fmt: skip
    use(first, second)
    analyse(client, pid)
    client.put(f"/api/projects/{pid}/questions/Q-02/answer", json={"answer": "Visa"})

    changes = analyse(client, pid, [login]).json()["changes"]
    found = requirements(client, pid)
    assert found["REQ-002"]["title"] == "Pay"  # Payment was not touched
    assert (found["REQ-001"]["title"], found["REQ-003"]["title"]) == ("Sign in", "Remember me")
    assert [x["code"] for x in changes["added"]] == ["REQ-003"] and changes["removed"] == []
    questions = {q["code"]: q for q in client.get(f"/api/projects/{pid}/questions").json()}
    assert questions["Q-02"]["answer"] == "Visa"  # a kept question keeps its answer and code
    assert sorted(q["question"] for q in questions.values()) == ["How long?", "Which cards?", "Which provider?"]
    assert len(questions) == 3 and "Q-03" in questions  # the new ones are numbered after the kept ones


def test_a_scoped_rerun_removes_only_its_own_requirements(client, shop, use):
    pid, login, _ = shop
    use(
        answer([requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt")]),
        answer([requirement("A", "Remember me", "login.txt")]),  # the Login file now says something else
    )
    analyse(client, pid)
    changes = analyse(client, pid, [login]).json()["changes"]
    assert [x["code"] for x in changes["removed"]] == ["REQ-001"]
    assert [x["code"] for x in changes["added"]] == ["REQ-003"]
    assert sorted(requirements(client, pid)) == ["REQ-002", "REQ-003"]


def test_several_features_in_one_analysis(client, shop, use):
    pid, login, payment = shop
    fake = use(answer([requirement("A", "Pay", "pay.txt")]))
    analyse(client, pid, [payment, login])
    assert "login.txt" in fake.calls[0]["content"] and "pay.txt" in fake.calls[0]["content"]


def test_a_feature_with_no_readable_text_is_refused_before_the_ai_is_called(client, shop, use):
    pid, _, _ = shop
    empty = add(client, pid, "Empty")
    fake = use(answer([]))
    response = analyse(client, pid, [empty])
    assert response.status_code == 422 and "chosen features" in response.json()["detail"]
    assert fake.calls == []


def test_an_unknown_feature_is_refused(client, shop, use):
    pid, _, _ = shop
    use(answer([]))
    assert analyse(client, pid, [999999]).status_code == 422


def test_a_file_in_two_features_makes_requirements_in_the_first_one_covered(client, use):
    pid = new_project(client)
    login, payment = add(client, pid, "Login"), add(client, pid, "Payment")
    upload(client, pid, "both.txt", [login, payment])
    use(answer([requirement("A", "Thing", "both.txt")]))
    analyse(client, pid, [payment])
    assert requirements(client, pid)["REQ-001"]["feature_id"] == payment


def test_the_latest_analysis_says_what_it_covered(client, shop, use):
    pid, login, _ = shop
    use(answer([requirement("A", "Sign in", "login.txt")]))
    analyse(client, pid, [login])
    assert client.get(f"/api/projects/{pid}/analysis").json()["feature_ids"] == [login]


def test_analysing_every_feature_counts_as_the_whole_project(client, shop, use):
    pid, login, payment = shop
    general = client.get(f"/api/projects/{pid}/features").json()[0]["id"]
    use(answer([requirement("A", "Sign in", "login.txt")]))
    assert analyse(client, pid, [general, login, payment]).json()["feature_ids"] == []


def test_pasted_text_in_a_scoped_run_does_not_duplicate_a_requirement(client, shop, use):
    pid, login, _ = shop
    general = client.get(f"/api/projects/{pid}/features").json()[0]["id"]
    pasted = requirement("P", "Guest checkout", "Pasted text")
    use(
        answer([requirement("A", "Sign in", "login.txt"), pasted]),
        answer([requirement("A", "Sign in", "login.txt"), pasted]),
    )
    body = {"pasted_text": "Guests can check out.", "feature_ids": []}
    client.post(f"/api/projects/{pid}/analysis", json=body)
    changes = client.post(f"/api/projects/{pid}/analysis", json={**body, "feature_ids": [login]}).json()["changes"]
    found = requirements(client, pid)
    assert {code: (r["title"], r["feature_id"]) for code, r in found.items()} == {
        "REQ-001": ("Sign in", login),
        "REQ-002": ("Guest checkout", general),  # one copy, still in its own feature
    }
    assert (changes["added"], changes["removed"], changes["unchanged"]) == ([], [], 2)


def test_a_scoped_run_leaves_other_features_requirements_that_do_not_come_back(client, shop, use):
    pid, login, payment = shop
    use(
        answer([requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt")]),
        answer([requirement("A", "Sign in", "login.txt")]),
    )
    analyse(client, pid)
    changes = analyse(client, pid, [login]).json()["changes"]
    assert sorted(requirements(client, pid)) == ["REQ-001", "REQ-002"] and changes["removed"] == []


def test_the_migration_marks_old_analyses_as_whole_project(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "0010")
    engine = create_engine(url)
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at) "
                "VALUES ('a', '', '', 'Web application', 'NOT_STARTED', '2026-12-01', '2026-12-01')"
            )
        )
        c.execute(
            text(
                "INSERT INTO analyses (project_id, result, changes, provider, model, created_at) "
                "VALUES (1, '{}', '{}', 'x', '', '2026-12-01')"
            )
        )
    engine.dispose()
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    with engine.connect() as c:
        assert c.execute(text("SELECT feature_ids FROM analyses")).scalar() == "[]"
    engine.dispose()
    command.downgrade(alembic_config(url), "0010")
