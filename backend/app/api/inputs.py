"""Input check: /api/projects/{project_id}/inputs/{output}."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.inputs import InputsRead
from ..services import inputs as service
from ..services.projects import ProjectNotFoundError

router = APIRouter(prefix="/api/projects/{project_id}/inputs", tags=["Inputs"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id


@router.get(
    "/{output}",
    response_model=InputsRead,
    summary="What would a new output be built from?",
    responses={404: {"description": "Project not found"}},
)
def suggest(
    project_id: DbId, output: Literal["plan", "scenarios", "test-cases"], session: Session = Depends(get_session)
):
    """Says what a new plan, scenario set or test case set would be built from, and whether it can be made now.

    It never uses the AI. `warnings` lists inputs that are not ready (flexible mode); `blocked` says why it cannot
    be made at all (or, in guided mode, why it is locked).
    """
    try:
        return service.suggest(session, project_id, output)
    except ProjectNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
