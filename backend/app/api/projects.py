"""Project endpoints: /api/projects."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.project import ProjectCreate, ProjectRead, ProjectUpdate
from ..services import projects as service

router = APIRouter(prefix="/api/projects", tags=["Projects"])

# SQLite ids are 64-bit; a larger number would crash the database lookup (500), so reject it with 422.
ProjectId = Annotated[int, Path(le=2**63 - 1, description="Project id")]

NOT_FOUND = {404: {"description": "Project not found"}}
NAME_TAKEN = {409: {"description": "A project with this name already exists"}}


def _not_found(project_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Project {project_id} not found.")


def _name_taken(name: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=f'A project named "{name}" already exists.')


@router.get("", response_model=list[ProjectRead], summary="List all projects")
def list_projects(session: Session = Depends(get_session)):
    return service.list_projects(session)


@router.post(
    "",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a project",
    responses=NAME_TAKEN,
)
def create_project(data: ProjectCreate, session: Session = Depends(get_session)):
    """Project names must be unique (case-insensitive)."""
    try:
        return service.create_project(session, data)
    except service.ProjectNameTakenError:
        raise _name_taken(data.name)


@router.get("/{project_id}", response_model=ProjectRead, summary="Get one project", responses=NOT_FOUND)
def get_project(project_id: ProjectId, session: Session = Depends(get_session)):
    try:
        return service.get_project(session, project_id)
    except service.ProjectNotFoundError:
        raise _not_found(project_id)


@router.patch(
    "/{project_id}", response_model=ProjectRead, summary="Edit a project", responses={**NOT_FOUND, **NAME_TAKEN}
)
def update_project(project_id: ProjectId, data: ProjectUpdate, session: Session = Depends(get_session)):
    """Send only the fields that change."""
    try:
        return service.update_project(session, project_id, data)
    except service.ProjectNotFoundError:
        raise _not_found(project_id)
    except service.FormatNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That test case format does not exist.")
    except service.ProjectNameTakenError:
        raise _name_taken(data.name or "")


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a project", responses=NOT_FOUND)
def delete_project(project_id: ProjectId, session: Session = Depends(get_session)):
    try:
        service.delete_project(session, project_id)
    except service.ProjectNotFoundError:
        raise _not_found(project_id)
