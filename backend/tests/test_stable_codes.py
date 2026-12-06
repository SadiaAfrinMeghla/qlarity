"""Stable requirement codes: kept when a requirement comes back, never reused, and a summary of what changed."""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.ai.fake import FakeProvider
from backend.app.db.session import enable_foreign_keys
from backend.app.models import Project, Requirement, RequirementFile
from backend.app.services import analysis, clarifications, requirement_codes


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_foreign_keys(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def project(session):
    p = Project(name="Apex")
    session.add(p)
    session.commit()
    session.refresh(p)
    session.add(
        RequirementFile(
            project_id=p.id,
            filename="brd.txt",
            file_type="TXT",
            size_bytes=10,
            stored_name="a.txt",
            extracted_text="Users can add items to the cart.",
        )
    )
    session.commit()
    return p.id


def requirement(key, title, quote="", description="", status="Confirmed"):
    return {
        "key": key,
        "module": "Shop",
        "title": title,
        "description": description,
        "type": "Functional",
        "status": status,
        "source": "brd.txt",
        "quote": quote,
    }


def answer(*requirements, questions=()):
    return {
        "objective": "Sell things",
        "functions": [],
        "summary": "",
        "requirements": list(requirements),
        "missing": [],
        "vague": [],
        "conflicts": [],
        "edge_cases": [],
        "questions": list(questions),
    }


def run(session, project, *requirements, **kwargs):
    return analysis.run_analysis(session, project, FakeProvider(answer=answer(*requirements, **kwargs)))


def codes(session, project):
    query = select(Requirement).where(Requirement.project_id == project)
    return {r.title: r.code for r in session.exec(query).all()}


def test_the_first_analysis_numbers_from_one_and_says_so(session, project):
    saved = run(session, project, requirement("A", "Cart"), requirement("B", "Pay"))
    assert codes(session, project) == {"Cart": "REQ-001", "Pay": "REQ-002"}
    assert saved.changes["first"] is True
    assert [x["code"] for x in saved.changes["added"]] == ["REQ-001", "REQ-002"]


def test_a_requirement_that_comes_back_keeps_its_code_even_if_the_order_changes(session, project):
    run(session, project, requirement("A", "Cart"), requirement("B", "Pay"))
    saved = run(session, project, requirement("A", "Pay"), requirement("B", "Cart"))
    assert codes(session, project) == {"Cart": "REQ-001", "Pay": "REQ-002"}
    assert saved.changes["first"] is False
    assert saved.changes["unchanged"] == 2 and saved.changes["added"] == saved.changes["removed"] == []
    assert {r["title"]: r["id"] for r in saved.result["requirements"]} == {"Cart": "REQ-001", "Pay": "REQ-002"}


def test_the_quote_matches_a_requirement_whose_title_was_reworded(session, project):
    run(session, project, requirement("A", "Cart", quote="Users can add items to the cart."))
    saved = run(session, project, requirement("A", "Add items to cart", quote="users can add items to the  cart"))
    assert codes(session, project) == {"Add items to cart": "REQ-001"}
    assert saved.changes["changed"] == [{"code": "REQ-001", "title": "Add items to cart", "fields": ["title"]}]


def test_a_new_requirement_gets_a_new_code_and_a_removed_code_is_never_reused(session, project):
    run(session, project, requirement("A", "Cart"), requirement("B", "Pay"))
    saved = run(session, project, requirement("A", "Cart"))  # Pay is gone
    assert [x["code"] for x in saved.changes["removed"]] == ["REQ-002"]
    saved = run(session, project, requirement("A", "Cart"), requirement("B", "Refunds"))
    assert codes(session, project) == {"Cart": "REQ-001", "Refunds": "REQ-003"}
    assert [x["code"] for x in saved.changes["added"]] == ["REQ-003"]


def test_a_changed_description_or_status_is_reported(session, project):
    run(session, project, requirement("A", "Cart", description="Add items."))
    saved = run(session, project, requirement("A", "Cart", description="Add up to 10 items.", status="Vague"))
    assert saved.changes["changed"][0]["fields"] == ["description", "status"]
    assert saved.changes["unchanged"] == 0


def test_two_requirements_with_the_same_title_are_matched_one_to_one(session, project):
    run(session, project, requirement("A", "Login"), requirement("B", "Login"))
    saved = run(session, project, requirement("A", "Login"), requirement("B", "Login"), requirement("C", "Login"))
    assert sorted(r["id"] for r in saved.result["requirements"]) == ["REQ-001", "REQ-002", "REQ-003"]
    assert [x["code"] for x in saved.changes["added"]] == ["REQ-003"]


def test_manual_requirements_are_untouched_and_their_codes_are_skipped(session, project):
    run(session, project, requirement("A", "Cart"))
    manual = clarifications.add_requirement(session, project, {"title": "Manual one"})
    assert manual.code == "REQ-002"
    saved = run(session, project, requirement("A", "Cart"), requirement("B", "Pay"))
    assert codes(session, project) == {"Cart": "REQ-001", "Manual one": "REQ-002", "Pay": "REQ-003"}
    assert "REQ-002" not in [x["code"] for x in saved.changes["removed"]]


def test_a_manual_requirement_never_takes_a_retired_code(session, project):
    run(session, project, requirement("A", "Cart"), requirement("B", "Pay"))
    run(session, project, requirement("A", "Cart"))  # REQ-002 retired
    manual = clarifications.add_requirement(session, project, {"title": "Manual one"})
    assert manual.code == "REQ-003"


def test_answers_follow_a_kept_requirement_and_questions_point_at_the_kept_code(session, project):
    question = {"requirement_key": "B", "question": "Which cards?", "reason": "", "suggested_answer": ""}
    run(session, project, requirement("A", "Cart"), requirement("B", "Pay"), questions=[question])
    clarifications.answer_question(session, project, "Q-01", "Visa")
    moved = {**question, "requirement_key": "A"}
    saved = run(session, project, requirement("A", "Pay"), requirement("B", "Cart"), questions=[moved])
    assert saved.result["questions"][0]["req"] == "REQ-002"
    from backend.app.models import Question

    kept = session.exec(select(Question).where(Question.project_id == project)).one()
    assert (kept.requirement_code, kept.answer, kept.status.value) == ("REQ-002", "Visa", "Answered")


def test_reserve_code_skips_taken_codes_and_only_goes_up(session, project):
    p = session.get(Project, project)
    assert requirement_codes.reserve_code(p, {"REQ-002"}) == "REQ-001"
    assert requirement_codes.reserve_code(p, {"REQ-002"}) == "REQ-003"
    assert p.requirement_counter == 3


def test_normalize_ignores_case_spacing_and_punctuation():
    assert requirement_codes.normalize("  Users CAN add, items! ") == requirement_codes.normalize("users can add items")


def test_the_api_returns_the_changes(client, monkeypatch):
    fake = FakeProvider(answer=answer(requirement("A", "Cart")))
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: fake)
    project = client.post("/api/projects", json={"name": "Apex"}).json()
    client.post(f"/api/projects/{project['id']}/analysis", json={"pasted_text": "Users can add items"})
    second = client.post(f"/api/projects/{project['id']}/analysis", json={"pasted_text": "Users can add items"})
    latest = client.get(f"/api/projects/{project['id']}/analysis").json()
    assert second.json()["changes"]["unchanged"] == 1
    assert latest["changes"] == second.json()["changes"]


# ---- the migration ----


def database_at_0008(tmp_path):
    from alembic import command
    from sqlalchemy import text

    from backend.app.db.migrate import alembic_config

    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "0008")
    engine = create_engine(url)
    with engine.begin() as c:
        for name in ("alpha", "beta"):
            c.execute(
                text(
                    "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at) "
                    "VALUES (:n, '', '', 'Web application', 'NOT_STARTED', '2026-12-01', '2026-12-01')"
                ),
                {"n": name},
            )
        for project_id, code in ((1, "REQ-001"), (1, "REQ-007"), (1, "weird")):
            c.execute(
                text(
                    "INSERT INTO requirements (project_id, code, module, title, description, type, status, source, "
                    "quote, origin, created_at) VALUES (:p, :c, 'M', 'T', '', 'Functional', 'Confirmed', '', '', "
                    "'AI', '2026-12-01')"
                ),
                {"p": project_id, "c": code},
            )
    engine.dispose()
    return url


def test_the_migration_starts_each_counter_at_the_highest_code_in_use(tmp_path):
    from alembic import command
    from sqlalchemy import text

    from backend.app.db.migrate import alembic_config

    url = database_at_0008(tmp_path)
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    with engine.connect() as c:
        counters = c.execute(text("SELECT requirement_counter FROM projects ORDER BY id")).scalars().all()
    engine.dispose()
    assert counters == [7, 0]


def test_the_migration_can_be_undone(tmp_path):
    from alembic import command
    from sqlalchemy import text

    from backend.app.db.migrate import alembic_config

    url = database_at_0008(tmp_path)
    command.upgrade(alembic_config(url), "head")
    command.downgrade(alembic_config(url), "0008")
    engine = create_engine(url)
    with engine.connect() as c:
        columns = [row[1] for row in c.execute(text("PRAGMA table_info(projects)"))]
        assert "requirement_counter" not in columns
        assert c.execute(text("SELECT COUNT(*) FROM requirements")).scalar() == 3
    engine.dispose()
