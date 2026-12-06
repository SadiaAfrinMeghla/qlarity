"""Test scenario endpoints: /api/projects/{project_id}/scenarios."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlmodel import Session

from ..ai import base
from ..ai.factory import get_provider
from ..db.session import get_session
from ..schemas.scenario import ScenarioIn, ScenarioSetRead, ScenarioUpdate, ScenarioVersionRead
from ..services import scenarios as service
from ..services.features import FeatureNotFoundError
from ..services.projects import ProjectNotFoundError
from .ai import ai_error
from .blocked import AcceptWarnings, conflict

FeatureId = Annotated[int | None, Query(ge=1, le=2**63 - 1, description="Only this feature; empty: all features")]

router = APIRouter(prefix="/api/projects/{project_id}/scenarios", tags=["Test scenarios"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
Code = Annotated[str, Path(max_length=20)]
NOT_FOUND = {404: {"description": "Project, scenario set or scenario not found"}}
BLOCKED = {409: {"description": "Not allowed right now; the message says why"}}
INVALID = {422: {"description": "Invalid data, or an unknown requirement code"}}
AI_ERRORS = {
    429: {"description": "AI quota used up"},
    502: {"description": "AI rejected the key or gave a bad answer"},
    503: {"description": "AI not configured, busy or unreachable"},
}
NOT_FOUND_ERRORS = (ProjectNotFoundError, service.ScenarioSetNotFoundError, service.ScenarioNotFoundError)


def _http(error: Exception) -> HTTPException:
    """Turn a service error into the right HTTP error. Messages are already safe to show."""
    if isinstance(error, ProjectNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if isinstance(error, service.ScenarioSetNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail="This project has no test scenarios yet.")
    if isinstance(error, service.ScenarioNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Scenario {error} not found.")
    if isinstance(error, service.ScenarioInvalidError):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))
    return conflict(error)


@router.post(
    "",
    response_model=ScenarioSetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generate test scenarios with the AI",
    responses={**NOT_FOUND, **BLOCKED, **AI_ERRORS},
)
def generate(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Built from the requirements (all, or one feature's). Unapproved requirements give a 409 with `warnings`; send
    `accept_warnings=true` to go ahead (flexible mode). Guided mode blocks. Each run makes a new version; with
    `feature_id`, only that feature's scenarios are replaced and the others are kept."""
    try:
        service.check_ready(session, project_id, accept_warnings, feature_id)  # gates before the AI is loaded
        provider = get_provider()
        scenario_set = service.generate(session, project_id, provider, accept_warnings, feature_id)
        return service.describe(session, scenario_set)
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (ProjectNotFoundError, service.ScenarioBlockedError) as error:
        raise _http(error)
    except base.AIError as error:
        raise ai_error(error)


@router.get("", response_model=ScenarioSetRead, summary="Get the current scenarios", responses=NOT_FOUND)
def current(project_id: DbId, session: Session = Depends(get_session)):
    """Each link is checked against today's requirements; `review_reasons` says what changed."""
    try:
        return service.describe(session, service.latest_set(session, project_id))
    except NOT_FOUND_ERRORS as error:
        raise _http(error)


@router.get("/versions", response_model=list[ScenarioVersionRead], summary="List every version", responses=NOT_FOUND)
def versions(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.versions(session, project_id)
    except ProjectNotFoundError as error:
        raise _http(error)


@router.post(
    "/items",
    response_model=ScenarioSetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a scenario by hand",
    responses={**NOT_FOUND, **INVALID},
)
def add(project_id: DbId, data: ScenarioIn, session: Session = Depends(get_session)):
    """Gets the next TS code. Editing an approved set keeps it and saves the change as a new draft version."""
    try:
        return service.describe(session, service.add_scenario(session, project_id, data.model_dump()))
    except (*NOT_FOUND_ERRORS, service.ScenarioInvalidError) as error:
        raise _http(error)


@router.patch(
    "/items/{code}", response_model=ScenarioSetRead, summary="Edit a scenario", responses={**NOT_FOUND, **INVALID}
)
def update(project_id: DbId, code: Code, data: ScenarioUpdate, session: Session = Depends(get_session)):
    """Send only the fields that change. Re-saving `requirement_codes` refreshes their snapshots."""
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    try:
        return service.describe(session, service.update_scenario(session, project_id, code, changes))
    except (*NOT_FOUND_ERRORS, service.ScenarioInvalidError) as error:
        raise _http(error)


@router.delete("/items/{code}", response_model=ScenarioSetRead, summary="Delete a scenario", responses=NOT_FOUND)
def delete(project_id: DbId, code: Code, session: Session = Depends(get_session)):
    try:
        return service.describe(session, service.delete_scenario(session, project_id, code))
    except NOT_FOUND_ERRORS as error:
        raise _http(error)


@router.post(
    "/review", response_model=ScenarioSetRead, summary="Mark the scenarios as reviewed after a change",
    responses={**NOT_FOUND, **BLOCKED},
)  # fmt: skip
def mark_reviewed(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Confirms the scenarios still hold for the current plan and requirements. Every link must be OK first."""
    try:
        return service.describe(session, service.mark_reviewed(session, project_id, accept_warnings, feature_id))
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (*NOT_FOUND_ERRORS, service.ScenarioBlockedError) as error:
        raise _http(error)


@router.post(
    "/approval", response_model=ScenarioSetRead, summary="Approve the current scenarios",
    responses={**NOT_FOUND, **BLOCKED},
)  # fmt: skip
def approve(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Approves every feature's scenarios, or only one feature's (`feature_id`). The version counts as Approved
    when every feature in it is approved."""
    try:
        return service.describe(session, service.approve(session, project_id, accept_warnings, feature_id))
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (*NOT_FOUND_ERRORS, service.ScenarioBlockedError) as error:
        raise _http(error)
