"""Requirements, clarification questions and approval: /api/projects/{project_id}/..."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.clarifications import AnswerIn, ApprovalRead, QuestionRead, RequirementRead
from ..services import clarifications as service
from ..services.projects import ProjectNotFoundError

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Requirements and clarifications"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
Code = Annotated[str, Path(max_length=20)]
NOT_FOUND = {404: {"description": "Project or question not found"}}
BLOCKED = {409: {"description": "Not allowed right now; the message says why"}}


def _not_found(error: Exception) -> HTTPException:
    what = "Project" if isinstance(error, ProjectNotFoundError) else "Question"
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"{what} not found.")


@router.get("/requirements", response_model=list[RequirementRead], summary="List requirements", responses=NOT_FOUND)
def list_requirements(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.list_requirements(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.get("/questions", response_model=list[QuestionRead], summary="List clarification questions", responses=NOT_FOUND)
def list_questions(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.list_questions(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.put("/questions/{code}/answer", response_model=QuestionRead, summary="Save an answer", responses=NOT_FOUND)
def answer_question(project_id: DbId, code: Code, data: AnswerIn, session: Session = Depends(get_session)):
    """Marks the question Answered. If the requirements were approved, they need approving again."""
    try:
        return service.answer_question(session, project_id, code, data.answer)
    except (ProjectNotFoundError, service.QuestionNotFoundError) as error:
        raise _not_found(error)


@router.post("/questions/{code}/reopen", response_model=QuestionRead, summary="Reopen a question to edit its answer",
             responses=NOT_FOUND)
def reopen_question(project_id: DbId, code: Code, session: Session = Depends(get_session)):
    try:
        return service.reopen_question(session, project_id, code)
    except (ProjectNotFoundError, service.QuestionNotFoundError) as error:
        raise _not_found(error)


@router.get("/requirements/approval", response_model=ApprovalRead, summary="Can the requirements be approved?",
            responses=NOT_FOUND)
def approval_status(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.approval_status(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.post("/requirements/approval", response_model=ApprovalRead, summary="Approve the requirements",
             responses={**NOT_FOUND, **BLOCKED})
def approve(project_id: DbId, session: Session = Depends(get_session)):
    """Allowed only when an analysis exists and every clarification question is answered."""
    try:
        return service.approve(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.ApprovalError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error))


@router.delete("/requirements/approval", response_model=ApprovalRead, summary="Reopen approved requirements",
               responses={**NOT_FOUND, **BLOCKED})
def reopen_requirements(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.reopen_requirements(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.ApprovalError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error))
