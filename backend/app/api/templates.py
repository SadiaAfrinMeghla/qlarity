"""Template endpoints: /api/templates. Templates are shared by every project."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.template import TemplateCreate, TemplateRead, TemplateUpdate
from ..services import templates as service

router = APIRouter(prefix="/api/templates", tags=["Templates"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id

NOT_FOUND = {404: {"description": "Template not found"}}
NAME_TAKEN = {409: {"description": "A template with this name already exists"}}


def _name_taken(name: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=f'A template named "{name}" already exists.')


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Template not found.")


@router.get("", response_model=list[TemplateRead], summary="List templates")
def list_templates(kind: Literal["analysis"] | None = Query(default=None), session: Session = Depends(get_session)):
    return service.list_templates(session, kind)


@router.post(
    "",
    response_model=TemplateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a template",
    responses=NAME_TAKEN,
)
def create_template(data: TemplateCreate, session: Session = Depends(get_session)):
    """Names are unique per kind (case-insensitive)."""
    try:
        return service.create_template(session, data.kind, data.name, data.instructions)
    except service.TemplateNameTakenError:
        raise _name_taken(data.name)


@router.patch(
    "/{template_id}",
    response_model=TemplateRead,
    summary="Change a template",
    responses={**NOT_FOUND, **NAME_TAKEN},
)
def update_template(template_id: DbId, data: TemplateUpdate, session: Session = Depends(get_session)):
    try:
        return service.update_template(session, template_id, data.name, data.instructions)
    except service.TemplateNotFoundError:
        raise _not_found()
    except service.TemplateNameTakenError:
        raise _name_taken(data.name or "")


@router.delete(
    "/{template_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a template", responses=NOT_FOUND
)
def delete_template(template_id: DbId, session: Session = Depends(get_session)):
    try:
        service.delete_template(session, template_id)
    except service.TemplateNotFoundError:
        raise _not_found()
