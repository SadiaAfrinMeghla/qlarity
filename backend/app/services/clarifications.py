"""Requirements, clarification answers and the approval gate. The server enforces the rules."""

from sqlmodel import Session, select

from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement, RequirementOrigin
from . import approvals, exports, features, requirement_codes
from .projects import get_project


class QuestionNotFoundError(Exception):
    pass


class RequirementNotFoundError(Exception):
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
    _clear_approval(session, project_id, _question_features(session, project_id, question))  # approve again
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


def reopen_question(session: Session, project_id: int, code: str) -> Question:
    """Mark an answered question as open again, so it can be edited. The answer text is kept."""
    question = _get_question(session, project_id, code)
    question.status = QuestionStatus.OPEN
    question.answered_at = None
    _clear_approval(session, project_id, _question_features(session, project_id, question))
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


def approval_status(session: Session, project_id: int) -> dict:
    """The whole project's approval, plus one row per feature (each feature can be approved on its own)."""
    project = get_project(session, project_id)
    requirements = list_requirements(session, project_id)
    questions = list_questions(session, project_id)
    open_count = sum(1 for q in questions if q.status == QuestionStatus.OPEN)
    blocker = _blocker(requirements, open_count, project)
    return {
        "approved": project.requirements_approved_at is not None,
        "approved_at": project.requirements_approved_at,
        "requirements": len(requirements),
        "open_questions": open_count,
        "can_approve": blocker is None,
        "reason": blocker or "",
        "features": _feature_rows(session, project_id, requirements, questions),
    }


def approve(session: Session, project_id: int, feature_id: int | None = None) -> dict:
    """Approve every feature's requirements, or only one feature's (`feature_id`)."""
    status = approval_status(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])  # raises FeatureNotFoundError
        status = next(row for row in status["features"] if row["feature_id"] == feature_id)
    if not status["can_approve"]:
        raise ApprovalError(status["reason"])
    requirements = [r for r in list_requirements(session, project_id) if feature_id in (None, r.feature_id)]
    answered = {q.requirement_code for q in list_questions(session, project_id) if q.status == QuestionStatus.ANSWERED}
    for req in requirements:
        if req.status != "Confirmed" and req.code in answered:  # its question is answered, so it is now clear
            req.status = "Confirmed"
            session.add(req)
    approvals.approve(session, project_id, {r.feature_id for r in requirements if r.feature_id is not None})
    session.commit()
    return approval_status(session, project_id)


def reopen_requirements(session: Session, project_id: int, feature_id: int | None = None) -> dict:
    """Un-approve every feature's requirements, or only one feature's (`feature_id`)."""
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])  # raises FeatureNotFoundError
        if not approvals.is_approved(session, project_id, feature_id):
            raise ApprovalError("This feature's requirements are not approved, so there is nothing to reopen.")
        _clear_approval(session, project_id, {feature_id})
    else:
        if project.requirements_approved_at is None and not any(r["approved"] for r in _feature_rows(
            session, project_id, list_requirements(session, project_id), list_questions(session, project_id)
        )):  # fmt: skip
            raise ApprovalError("The requirements are not approved, so there is nothing to reopen.")
        _clear_approval(session, project_id)
    session.commit()
    return approval_status(session, project_id)


def add_requirement(session: Session, project_id: int, fields: dict) -> Requirement:
    """A requirement written by a person. It is kept when the analysis runs again."""
    project = get_project(session, project_id)
    taken = {r.code for r in list_requirements(session, project_id)}
    requirement = Requirement(
        project_id=project_id,
        code=requirement_codes.reserve_code(project, taken),
        origin=RequirementOrigin.MANUAL,
        feature_id=features.default_feature(session, project_id).id,
        **fields,
    )
    _clear_approval(session, project_id, {requirement.feature_id})
    session.add(project)
    session.add(requirement)
    session.commit()
    session.refresh(requirement)
    return requirement


def _get_requirement(session: Session, project_id: int, code: str) -> Requirement:
    get_project(session, project_id)
    query = select(Requirement).where(Requirement.project_id == project_id, Requirement.code == code.strip().upper())
    requirement = session.exec(query).first()
    if requirement is None:
        raise RequirementNotFoundError(code)
    return requirement


# Fields that only point somewhere else. Changing them does not change what the requirement says.
REFERENCE_FIELDS = {"external_ref"}


def update_requirement(session: Session, project_id: int, code: str, changes: dict) -> Requirement:
    requirement = _get_requirement(session, project_id, code)
    changed = set()
    for field, value in changes.items():
        if getattr(requirement, field) != value:
            setattr(requirement, field, value)
            changed.add(field)
    if changed:
        if changed - REFERENCE_FIELDS:  # a reference alone keeps the approval
            _clear_approval(session, project_id, {requirement.feature_id})
        session.add(requirement)
        session.commit()
        session.refresh(requirement)
    return requirement


def delete_requirement(session: Session, project_id: int, code: str) -> None:
    requirement = _get_requirement(session, project_id, code)
    session.delete(requirement)
    _clear_approval(session, project_id, {requirement.feature_id})
    session.commit()


def export_questions(session: Session, project_id: int, kind: str) -> tuple[bytes | str, str]:
    """The questions as an Excel workbook ("xlsx") or an email-ready text ("email"), with a file name."""
    project = get_project(session, project_id)
    questions = list_questions(session, project_id)
    requirements = list_requirements(session, project_id)
    if kind == "xlsx":
        return exports.questions_workbook(project, questions, requirements), exports.safe_filename(
            project.name, "clarifications.xlsx"
        )
    return exports.questions_email(project, questions, requirements), exports.safe_filename(
        project.name, "clarifications-email.txt"
    )


def _blocker(requirements: list[Requirement], open_count: int, project: Project) -> str | None:
    if project.requirements_approved_at is not None:
        return "The requirements are already approved."
    if not requirements:
        return "Run the Requirement Analysis first."
    if open_count:
        plural = "questions are" if open_count > 1 else "question is"
        return f"{open_count} clarification {plural} still open. Answer every question before approving."
    return None


def _feature_rows(session: Session, project_id: int, requirements: list, questions: list) -> list[dict]:
    """One approval row per feature. A question about the whole document ("—") is open for every feature."""
    known = {r.code for r in requirements}
    general = sum(1 for q in questions if q.status == QuestionStatus.OPEN and q.requirement_code not in known)
    rows = []
    for feature in features.list_features(session, project_id):
        codes = {r.code for r in requirements if r.feature_id == feature.id}
        open_count = general + sum(
            1 for q in questions if q.status == QuestionStatus.OPEN and q.requirement_code in codes
        )
        if feature.requirements_approved_at is not None:
            blocker = "This feature's requirements are already approved."
        elif not codes:
            blocker = "This feature has no requirements yet. Upload its file and analyse it first."
        elif open_count:
            plural = "questions are" if open_count > 1 else "question is"
            blocker = f"{open_count} clarification {plural} still open for this feature. Answer them before approving."
        else:
            blocker = None
        rows.append({"feature_id": feature.id, "name": feature.name,
                     "approved": feature.requirements_approved_at is not None,
                     "approved_at": feature.requirements_approved_at, "requirements": len(codes),
                     "open_questions": open_count, "can_approve": blocker is None,
                     "reason": blocker or ""})  # fmt: skip
    return rows


def _question_features(session: Session, project_id: int, question: Question) -> set[int | None] | None:
    """The feature a question is about, or None (every feature) for a question about the whole document."""
    query = select(Requirement.feature_id).where(
        Requirement.project_id == project_id, Requirement.code == question.requirement_code
    )
    found = session.exec(query).first()
    return None if found is None else {found}


def _clear_approval(session: Session, project_id: int, feature_ids: set[int | None] | None = None) -> None:
    """Un-approve the features a change touches (every feature when None), and the project as a whole."""
    approvals.clear(session, project_id, feature_ids)
