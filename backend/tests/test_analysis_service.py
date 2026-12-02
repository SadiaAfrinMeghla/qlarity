"""Tests for running and saving a Requirement Analysis. A fake provider stands in for the real AI."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.ai.base import AIUnavailableError
from backend.app.ai.fake import FakeProvider
from backend.app.db.session import enable_foreign_keys
from backend.app.models import (
    Analysis,
    Project,
    Question,
    QuestionStatus,
    Requirement,
    RequirementFile,
    RequirementOrigin,
)
from backend.app.services import analysis
from backend.app.services.projects import ProjectNotFoundError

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
            "source": "brd.txt",
        }
    ],
    "missing": [],
    "vague": [],
    "conflicts": [],
    "edge_cases": [],
    "questions": [],
}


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
            extracted_text="CHK-01 Add to cart",
        )
    )
    session.commit()
    return p.id


def test_run_saves_the_result(session, project):
    fake = FakeProvider(answer=AI_ANSWER)
    saved = analysis.run_analysis(session, project, fake)
    assert saved.id is not None
    assert saved.result["requirements"][0]["id"] == "REQ-001"
    assert saved.provider == "fake"
    assert "=== File: brd.txt ===" in fake.calls[0]["content"]


def test_pasted_text_is_sent_too(session, project):
    fake = FakeProvider(answer=AI_ANSWER)
    analysis.run_analysis(session, project, fake, pasted_text="CHK-02 Coupon")
    assert "CHK-02 Coupon" in fake.calls[0]["content"]


def test_latest_returns_the_newest_run(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=AI_ANSWER))
    second = analysis.run_analysis(session, project, FakeProvider(answer={**AI_ANSWER, "summary": "Second"}))
    assert analysis.get_latest(session, project).id == second.id
    assert analysis.get_latest(session, project).result["summary"] == "Second"


def test_result_survives_a_new_session(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=AI_ANSWER))
    session.expire_all()  # forget cached objects, so the next read comes from the database
    assert analysis.get_latest(session, project).result["objective"] == "Checkout"


def test_nothing_is_saved_when_the_ai_fails(session, project):
    with pytest.raises(AIUnavailableError):
        analysis.run_analysis(session, project, FakeProvider(error=AIUnavailableError("busy")))
    assert session.exec(select(Analysis)).all() == []


def test_no_text_fails_before_the_ai_is_called(session):
    p = Project(name="Empty")
    session.add(p)
    session.commit()
    fake = FakeProvider(answer=AI_ANSWER)
    with pytest.raises(analysis.AnalysisInputError):
        analysis.run_analysis(session, p.id, fake)
    assert fake.calls == []  # no quota used


def test_latest_without_any_run(session, project):
    with pytest.raises(analysis.NoAnalysisError):
        analysis.get_latest(session, project)


def test_missing_project(session):
    with pytest.raises(ProjectNotFoundError):
        analysis.run_analysis(session, 999, FakeProvider(answer=AI_ANSWER))
    with pytest.raises(ProjectNotFoundError):
        analysis.get_latest(session, 999)


def test_deleting_the_project_deletes_its_analyses(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=AI_ANSWER))
    session.delete(session.get(Project, project))
    session.commit()
    assert session.exec(select(Analysis)).all() == []


def two_req_answer(**overrides):
    answer = {
        **AI_ANSWER,
        "requirements": [
            {
                "key": "R1",
                "module": "Cart",
                "title": "Add to cart",
                "description": "",
                "type": "Functional",
                "status": "Confirmed",
                "source": "brd.txt",
            },
            {
                "key": "R2",
                "module": "Pay",
                "title": "Payment methods",
                "description": "",
                "type": "Functional",
                "status": "Needs clarification",
                "source": "brd.txt",
            },
        ],
        "questions": [
            {
                "requirement_key": "R2",
                "question": "Which cards are accepted?",
                "reason": "Missing.",
                "suggested_answer": "Visa",
            }
        ],
    }
    answer.update(overrides)
    return answer


def rows(session, model, project_id):
    return list(session.exec(select(model).where(model.project_id == project_id).order_by(model.code)).all())


def test_run_fills_the_requirements_and_questions_tables(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=two_req_answer()))
    reqs = rows(session, Requirement, project)
    assert [(r.code, r.title, r.origin) for r in reqs] == [
        ("REQ-001", "Add to cart", RequirementOrigin.AI),
        ("REQ-002", "Payment methods", RequirementOrigin.AI),
    ]
    questions = rows(session, Question, project)
    assert [(q.code, q.requirement_code, q.status) for q in questions] == [("Q-01", "REQ-002", QuestionStatus.OPEN)]


def test_rerun_replaces_ai_rows_without_unique_clashes(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=two_req_answer()))
    analysis.run_analysis(session, project, FakeProvider(answer=AI_ANSWER))
    assert [r.code for r in rows(session, Requirement, project)] == ["REQ-001"]
    assert rows(session, Question, project) == []


def test_rerun_keeps_answers_to_the_same_question(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=two_req_answer()))
    q = rows(session, Question, project)[0]
    q.answer, q.status, q.answered_at = "Visa and Mastercard", QuestionStatus.ANSWERED, datetime.now(UTC)
    session.add(q)
    session.commit()

    reworded = two_req_answer(
        questions=[
            {
                "requirement_key": "R2",
                "question": "  which CARDS are   accepted? ",
                "reason": "",
                "suggested_answer": "",
            }
        ]
    )
    analysis.run_analysis(session, project, FakeProvider(answer=reworded))
    q = rows(session, Question, project)[0]
    assert (q.answer, q.status) == ("Visa and Mastercard", QuestionStatus.ANSWERED)


def test_manual_requirement_keeps_its_code_and_ai_codes_skip_it(session, project):
    session.add(Requirement(project_id=project, code="REQ-002", title="Manual one", origin=RequirementOrigin.MANUAL))
    session.commit()
    saved = analysis.run_analysis(session, project, FakeProvider(answer=two_req_answer()))
    codes = {r.title: r.code for r in rows(session, Requirement, project)}
    assert codes == {"Add to cart": "REQ-001", "Manual one": "REQ-002", "Payment methods": "REQ-003"}
    # every reference follows the new code: the question, and the saved analysis the screens read
    assert [q.requirement_code for q in rows(session, Question, project)] == ["REQ-003"]
    assert [r["id"] for r in saved.result["requirements"]] == ["REQ-001", "REQ-003"]
    assert saved.result["questions"][0]["req"] == "REQ-003"


def test_whole_document_references_are_not_renumbered(session, project):
    session.add(Requirement(project_id=project, code="REQ-001", title="Manual", origin=RequirementOrigin.MANUAL))
    session.commit()
    answer = two_req_answer(
        questions=[{"requirement_key": "", "question": "Which browsers?", "reason": "", "suggested_answer": ""}]
    )
    saved = analysis.run_analysis(session, project, FakeProvider(answer=answer))
    assert saved.result["questions"][0]["req"] == "—"


def test_rerun_resets_approval(session, project):
    p = session.get(Project, project)
    p.requirements_approved_at = datetime.now(UTC)
    session.add(p)
    session.commit()
    analysis.run_analysis(session, project, FakeProvider(answer=AI_ANSWER))
    assert session.get(Project, project).requirements_approved_at is None


def test_failed_run_leaves_the_old_requirements_alone(session, project):
    analysis.run_analysis(session, project, FakeProvider(answer=two_req_answer()))
    with pytest.raises(AIUnavailableError):
        analysis.run_analysis(session, project, FakeProvider(error=AIUnavailableError("busy")))
    assert len(rows(session, Requirement, project)) == 2
    assert len(rows(session, Question, project)) == 1
