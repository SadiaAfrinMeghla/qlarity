"""Requirements, clarification questions and approval: /api/projects/{project_id}/..."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.clarifications import (
    AnswerIn,
    ApprovalRead,
    QuestionRead,
    RequirementCreate,
    RequirementRead,
    RequirementUpdate,
)
from ..services import clarifications as service
from ..services.features import FeatureNotFoundError
from ..services.projects import ProjectNotFoundError

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Requirements and clarifications"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
Code = Annotated[str, Path(max_length=20)]
FeatureId = Annotated[int | None, Query(ge=1, le=2**63 - 1, description="Only this feature; empty: every feature")]
NO_FEATURE = "That feature does not exist."
NOT_FOUND = {404: {"description": "Project, requirement or question not found"}}
BLOCKED = {409: {"description": "Not allowed right now; the message says why"}}


def _not_found(error: Exception) -> HTTPException:
    what = {ProjectNotFoundError: "Project", service.RequirementNotFoundError: "Requirement"}.get(
        type(error), "Question"
    )
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"{what} not found.")


@router.get("/requirements", response_model=list[RequirementRead], summary="List requirements", responses=NOT_FOUND)
def list_requirements(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.list_requirements(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.get(
    "/questions", response_model=list[QuestionRead], summary="List clarification questions", responses=NOT_FOUND
)
def list_questions(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.list_questions(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/questions/export.xlsx",
    summary="Download the questions as an Excel file",
    responses=NOT_FOUND,
    response_class=Response,
)
def export_questions_xlsx(project_id: DbId, session: Session = Depends(get_session)):
    """Every question with its answer and status, to send to a BA or client."""
    try:
        content, filename = service.export_questions(session, project_id, "xlsx")
    except ProjectNotFoundError as error:
        raise _not_found(error)
    return Response(content, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get(
    "/questions/export.txt",
    summary="The open questions as email-ready text",
    responses=NOT_FOUND,
    response_class=Response,
)
def export_questions_email(project_id: DbId, session: Session = Depends(get_session)):
    try:
        content, _ = service.export_questions(session, project_id, "email")
    except ProjectNotFoundError as error:
        raise _not_found(error)
    return Response(content, media_type="text/plain; charset=utf-8")


@router.put("/questions/{code}/answer", response_model=QuestionRead, summary="Save an answer", responses=NOT_FOUND)
def answer_question(project_id: DbId, code: Code, data: AnswerIn, session: Session = Depends(get_session)):
    """Marks the question Answered. If the requirements were approved, they need approving again."""
    try:
        return service.answer_question(session, project_id, code, data.answer)
    except (ProjectNotFoundError, service.QuestionNotFoundError) as error:
        raise _not_found(error)


@router.post(
    "/questions/{code}/reopen",
    response_model=QuestionRead,
    summary="Reopen a question to edit its answer",
    responses=NOT_FOUND,
)
def reopen_question(project_id: DbId, code: Code, session: Session = Depends(get_session)):
    try:
        return service.reopen_question(session, project_id, code)
    except (ProjectNotFoundError, service.QuestionNotFoundError) as error:
        raise _not_found(error)


@router.get(
    "/requirements/approval",
    response_model=ApprovalRead,
    summary="Can the requirements be approved?",
    responses=NOT_FOUND,
)
def approval_status(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.approval_status(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.post(
    "/requirements/approval",
    response_model=ApprovalRead,
    summary="Approve the requirements",
    responses={**NOT_FOUND, **BLOCKED},
)
def approve(project_id: DbId, feature_id: FeatureId = None, session: Session = Depends(get_session)):
    """Allowed only when there are requirements and every clarification question is answered. With `feature_id`,
    only that feature's requirements and questions count, and only that feature is approved."""
    try:
        return service.approve(session, project_id, feature_id)
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=NO_FEATURE)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.ApprovalError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error))


@router.delete(
    "/requirements/approval",
    response_model=ApprovalRead,
    summary="Reopen approved requirements",
    responses={**NOT_FOUND, **BLOCKED},
)
def reopen_requirements(project_id: DbId, feature_id: FeatureId = None, session: Session = Depends(get_session)):
    try:
        return service.reopen_requirements(session, project_id, feature_id)
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=NO_FEATURE)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.ApprovalError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error))


# These use /requirements/{code}, so they must come after /requirements/approval:
# FastAPI matches routes in order, and {code} would otherwise also match the word "approval".


@router.post(
    "/requirements",
    response_model=RequirementRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a requirement by hand",
    responses=NOT_FOUND,
)
def add_requirement(project_id: DbId, data: RequirementCreate, session: Session = Depends(get_session)):
    """Gets the next free REQ code. Kept when the analysis runs again. Clears any approval."""
    try:
        return service.add_requirement(session, project_id, data.model_dump())
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.patch("/requirements/{code}", response_model=RequirementRead, summary="Edit a requirement", responses=NOT_FOUND)
def update_requirement(project_id: DbId, code: Code, data: RequirementUpdate, session: Session = Depends(get_session)):
    """Send only the fields that change. A real change clears any approval."""
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    try:
        return service.update_requirement(session, project_id, code, changes)
    except (ProjectNotFoundError, service.RequirementNotFoundError) as error:
        raise _not_found(error)


@router.delete(
    "/requirements/{code}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a requirement", responses=NOT_FOUND
)
def delete_requirement(project_id: DbId, code: Code, session: Session = Depends(get_session)):
    try:
        service.delete_requirement(session, project_id, code)
    except (ProjectNotFoundError, service.RequirementNotFoundError) as error:
        raise _not_found(error)
