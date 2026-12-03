"""QA test plan endpoints: /api/projects/{project_id}/test-plan."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..ai import base
from ..ai.factory import get_provider
from ..db.session import get_session
from ..models.test_plan import TestPlan
from ..schemas.test_plan import PlanGenerateIn, PlanVersionRead, SectionIn, TestPlanRead
from ..services import test_plans as service
from ..services.projects import ProjectNotFoundError, get_project
from .ai import ai_error
from .blocked import AcceptWarnings, conflict

router = APIRouter(prefix="/api/projects/{project_id}/test-plan", tags=["QA test plan"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
NOT_FOUND = {404: {"description": "Project, plan or section not found"}}
BLOCKED = {409: {"description": "Not allowed right now; the message says why"}}
AI_ERRORS = {
    429: {"description": "AI quota used up"},
    502: {"description": "AI rejected the key or gave a bad answer"},
    503: {"description": "AI not configured, busy or unreachable"},
}


def _read(session: Session, plan: TestPlan) -> TestPlanRead:
    project = get_project(session, plan.project_id)
    return TestPlanRead(**plan.model_dump(), needs_review=service.needs_review(plan, project))


def _not_found(error: Exception) -> HTTPException:
    what = {ProjectNotFoundError: "Project", service.SectionNotFoundError: "Section"}.get(type(error), "QA plan")
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"{what} not found.")


@router.post(
    "",
    response_model=TestPlanRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a QA plan with the AI",
    responses={**NOT_FOUND, **BLOCKED, **AI_ERRORS},
)
def generate(
    project_id: DbId,
    data: PlanGenerateIn | None = None,
    accept_warnings: AcceptWarnings = False,
    session: Session = Depends(get_session),
):
    """Built from the requirements. Unapproved requirements give a 409 with `warnings`; send `accept_warnings=true`
    to go ahead (flexible mode). Guided mode blocks. Each run makes a new version and uses one AI request."""
    try:
        provider = get_provider()
        plan = service.generate(session, project_id, provider, data.notes if data else "", accept_warnings)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.PlanBlockedError as error:
        raise conflict(error)
    except base.AIError as error:
        raise ai_error(error)
    return _read(session, plan)


@router.get("", response_model=TestPlanRead, summary="Get the current QA plan", responses=NOT_FOUND)
def current(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return _read(session, service.latest(session, project_id))
    except (ProjectNotFoundError, service.PlanNotFoundError) as error:
        raise _not_found(error)


@router.get("/versions", response_model=list[PlanVersionRead], summary="List every plan version", responses=NOT_FOUND)
def versions(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.versions(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.put("/sections/{key}", response_model=TestPlanRead, summary="Edit one section", responses=NOT_FOUND)
def update_section(project_id: DbId, key: str, data: SectionIn, session: Session = Depends(get_session)):
    """A draft changes in place. Editing an approved plan keeps it and saves the edit as a new draft version."""
    try:
        return _read(session, service.update_section(session, project_id, key, data.body))
    except (ProjectNotFoundError, service.PlanNotFoundError, service.SectionNotFoundError) as error:
        raise _not_found(error)


@router.post(
    "/approval", response_model=TestPlanRead, summary="Approve the current plan", responses={**NOT_FOUND, **BLOCKED}
)
def approve(project_id: DbId, accept_warnings: AcceptWarnings = False, session: Session = Depends(get_session)):
    try:
        return _read(session, service.approve(session, project_id, accept_warnings))
    except (ProjectNotFoundError, service.PlanNotFoundError) as error:
        raise _not_found(error)
    except service.PlanBlockedError as error:
        raise conflict(error)
