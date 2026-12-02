"""Requirements, clarification answers and the approval gate. The server enforces the rules."""

from sqlmodel import Session, select

from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from .projects import get_project


class QuestionNotFoundError(Exception):
    pass


class ApprovalError(Exception):
    """The requirements cannot be approved (or reopened) right now. str(error) is safe to show to the user."""


def list_requirements(session: Session, project_id: int) -> list[Requirement]:
    get_project(session, project_id)
    query = select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.code)
    return list(session.exec(query).all())


def list_questions(session: Session, project_id: int) -> list[Question]:
    get_project(session, project_id)
    query = select(Question).where(Question.project_id == project_id).order_by(Question.code)
    return list(session.exec(query).all())


def _get_question(session: Session, project_id: int, code: str) -> Question:
    get_project(session, project_id)
    query = select(Question).where(Question.project_id == project_id, Question.code == code.strip().upper())
    question = session.exec(query).first()
    if question is None:
        raise QuestionNotFoundError(code)
    return question


def answer_question(session: Session, project_id: int, code: str, answer: str) -> Question:
    question = _get_question(session, project_id, code)
    question.answer = answer
    question.status = QuestionStatus.ANSWERED
    question.answered_at = utc_now()
    _clear_approval(session, project_id)  # a changed answer means the requirements need approving again
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


def reopen_question(session: Session, project_id: int, code: str) -> Question:
    """Mark an answered question as open again, so it can be edited. The answer text is kept."""
    question = _get_question(session, project_id, code)
    question.status = QuestionStatus.OPEN
    question.answered_at = None
    _clear_approval(session, project_id)
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


def approval_status(session: Session, project_id: int) -> dict:
    project = get_project(session, project_id)
    requirements = list_requirements(session, project_id)
    open_count = sum(1 for q in list_questions(session, project_id) if q.status == QuestionStatus.OPEN)
    blocker = _blocker(requirements, open_count, project)
    return {
        "approved": project.requirements_approved_at is not None,
        "approved_at": project.requirements_approved_at,
        "requirements": len(requirements),
        "open_questions": open_count,
        "can_approve": blocker is None,
        "reason": blocker or "",
    }


def approve(session: Session, project_id: int) -> dict:
    status = approval_status(session, project_id)
    if not status["can_approve"]:
        raise ApprovalError(status["reason"])
    project = session.get(Project, project_id)
    project.requirements_approved_at = utc_now()
    session.add(project)
    session.commit()
    return approval_status(session, project_id)


def reopen_requirements(session: Session, project_id: int) -> dict:
    project = get_project(session, project_id)
    if project.requirements_approved_at is None:
        raise ApprovalError("The requirements are not approved, so there is nothing to reopen.")
    _clear_approval(session, project_id)
    session.commit()
    return approval_status(session, project_id)


def _blocker(requirements: list[Requirement], open_count: int, project: Project) -> str | None:
    if project.requirements_approved_at is not None:
        return "The requirements are already approved."
    if not requirements:
        return "Run the Requirement Analysis first."
    if open_count:
        plural = "questions are" if open_count > 1 else "question is"
        return f"{open_count} clarification {plural} still open. Answer every question before approving."
    return None


def _clear_approval(session: Session, project_id: int) -> None:
    project = session.get(Project, project_id)
    if project.requirements_approved_at is not None:
        project.requirements_approved_at = None
        session.add(project)
