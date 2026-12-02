"""Tests for running and saving a Requirement Analysis. A fake provider stands in for the real AI."""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.ai.base import AIUnavailableError
from backend.app.ai.fake import FakeProvider
from backend.app.db.session import enable_foreign_keys
from backend.app.models import Analysis, Project, RequirementFile
from backend.app.services import analysis
from backend.app.services.projects import ProjectNotFoundError

AI_ANSWER = {
    "objective": "Checkout", "summary": "Small", "functions": ["Cart"],
    "requirements": [{"key": "R1", "module": "Cart", "title": "Add to cart", "description": "", "type": "Functional",
                      "status": "Confirmed", "source": "brd.txt"}],
    "missing": [], "vague": [], "conflicts": [], "edge_cases": [], "questions": [],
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
    session.add(RequirementFile(project_id=p.id, filename="brd.txt", file_type="TXT", size_bytes=10,
                                stored_name="a.txt", extracted_text="CHK-01 Add to cart"))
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
