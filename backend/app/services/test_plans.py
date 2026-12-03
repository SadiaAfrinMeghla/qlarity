"""QA test plans: generate with the agent, read, edit a section, approve. The server enforces the gates."""

from sqlmodel import Session, func, select

from ..agents import qa_plan
from ..ai.base import AIProvider
from ..models.analysis import Analysis
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.test_plan import PlanStatus, TestPlan
from . import built_from, workflow
from .projects import get_project

SECTION_KEYS = {key for key, _, _ in qa_plan.SECTIONS}
NO_REQUIREMENTS = "There are no requirements yet. Run the Requirement Analysis first."
REQUIREMENTS_FIRST = "Approve the requirements first. The QA plan is based on approved requirements."


class PlanNotFoundError(Exception):
    pass


class SectionNotFoundError(Exception):
    pass


class PlanBlockedError(workflow.BlockedError):
    """The plan cannot be generated or approved right now. str(error) is safe to show to the user."""


def needs_review(plan: TestPlan, project: Project) -> bool:
    """True when the requirements were approved again (or reopened) after this plan was made."""
    return plan.requirements_approved_at != project.requirements_approved_at


def check_inputs(session: Session, project: Project) -> tuple[str | None, list[str]]:
    """(a reason the plan can never be made now, or None; warnings a person may accept) for a new plan."""
    count = session.exec(
        select(func.count()).select_from(Requirement).where(Requirement.project_id == project.id)
    ).one()
    if not count:
        return NO_REQUIREMENTS, []
    return None, [REQUIREMENTS_FIRST] if project.requirements_approved_at is None else []


def generate(
    session: Session, project_id: int, provider: AIProvider, notes: str = "", accept_warnings: bool = False
) -> TestPlan:
    """Draft a new plan version from the requirements. Nothing is saved if the AI fails.

    Unapproved requirements are a warning (a block in guided mode); no requirements at all is always a block.
    """
    project = get_project(session, project_id)
    blocked, warnings = check_inputs(session, project)
    if blocked:
        raise PlanBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, PlanBlockedError)

    data = _plan_input(session, project, notes)
    result = qa_plan.plan(provider, data)  # slow: the AI call happens here
    plan = TestPlan(
        project_id=project_id,
        version=_next_version(session, project_id),
        sections=result["sections"],
        warnings=result["warnings"],
        notes=notes,
        provider=provider.name,
        model=getattr(provider, "model", ""),
        requirements_approved_at=project.requirements_approved_at,
        built_from=built_from.record(built_from.requirements(project)),
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def latest(session: Session, project_id: int) -> TestPlan:
    get_project(session, project_id)
    query = select(TestPlan).where(TestPlan.project_id == project_id).order_by(TestPlan.version.desc()).limit(1)
    plan = session.exec(query).first()
    if plan is None:
        raise PlanNotFoundError(project_id)
    return plan


def versions(session: Session, project_id: int) -> list[TestPlan]:
    get_project(session, project_id)
    query = select(TestPlan).where(TestPlan.project_id == project_id).order_by(TestPlan.version.desc())
    return list(session.exec(query).all())


def update_section(session: Session, project_id: int, key: str, body: str) -> TestPlan:
    """Edit one section. A draft is changed in place; an approved plan is kept, and the edit becomes a new draft."""
    if key not in SECTION_KEYS:
        raise SectionNotFoundError(key)
    current = latest(session, project_id)
    sections = [{**s, "body": body} if s["key"] == key else s for s in current.sections]
    if sections == current.sections:
        return current  # nothing changed

    known = {r.code for r in session.exec(select(Requirement).where(Requirement.project_id == project_id)).all()}
    warnings = qa_plan.code_warnings(sections, known)
    if current.status == PlanStatus.DRAFT:
        current.sections, current.warnings = sections, warnings
        plan = current
    else:
        plan = TestPlan(
            project_id=project_id,
            version=current.version + 1,
            sections=sections,
            warnings=warnings,
            notes=current.notes,
            provider="manual",
            requirements_approved_at=current.requirements_approved_at,
            built_from=current.built_from,
        )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def approve(session: Session, project_id: int, accept_warnings: bool = False) -> TestPlan:
    project = get_project(session, project_id)
    plan = latest(session, project_id)
    if plan.status == PlanStatus.APPROVED:
        raise PlanBlockedError(f"Plan v{plan.version} is already approved.")
    warnings = []
    if project.requirements_approved_at is None:
        warnings.append("The requirements are not approved. Approve them before approving the plan.")
    elif needs_review(plan, project):
        warnings.append("The requirements changed after this plan was made. Generate the plan again.")
    workflow.enforce(project, warnings, accept_warnings, PlanBlockedError)
    plan.status = PlanStatus.APPROVED
    plan.approved_at = utc_now()
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _plan_input(session: Session, project: Project, notes: str) -> qa_plan.PlanInput:
    """Everything the agent may see, read from the database."""
    analysis = session.exec(
        select(Analysis).where(Analysis.project_id == project.id).order_by(Analysis.id.desc()).limit(1)
    ).first()
    result = analysis.result if analysis else {}
    requirements = session.exec(
        select(Requirement).where(Requirement.project_id == project.id).order_by(Requirement.code)
    ).all()
    answered = session.exec(
        select(Question)
        .where(Question.project_id == project.id, Question.status == QuestionStatus.ANSWERED)
        .order_by(Question.code)
    ).all()
    return qa_plan.PlanInput(
        project_name=project.name,
        objective=result.get("objective", ""),
        summary=result.get("summary", ""),
        requirements=[
            {"code": r.code, "module": r.module, "type": r.type, "title": r.title, "description": r.description}
            for r in requirements
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer} for q in answered
        ],
        notes=notes,
    )


def _next_version(session: Session, project_id: int) -> int:
    highest = session.exec(select(func.max(TestPlan.version)).where(TestPlan.project_id == project_id)).one()
    return (highest or 0) + 1
