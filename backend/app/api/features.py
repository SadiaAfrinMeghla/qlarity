"""Feature endpoints: /api/projects/{project_id}/features."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.feature import FeatureCreate, FeatureOrder, FeatureRead, FeatureUpdate
from ..services import features as service
from ..services.projects import ProjectNotFoundError

router = APIRouter(prefix="/api/projects/{project_id}/features", tags=["Features"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id

NOT_FOUND = {404: {"description": "Project or feature not found"}}
NAME_TAKEN = {409: {"description": "A feature with this name already exists in the project"}}


def _not_found(error: Exception) -> HTTPException:
    what = "Project" if isinstance(error, ProjectNotFoundError) else "Feature"
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"{what} not found.")


def _name_taken(name: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=f'A feature named "{name}" already exists in this project.')


def _read(session: Session, items: list) -> list[FeatureRead]:
    counted = service.counts(session, items)
    return [
        FeatureRead(
            id=f.id,
            project_id=f.project_id,
            name=f.name,
            position=f.position,
            file_count=counted[f.id][0],
            requirement_count=counted[f.id][1],
        )
        for f in items
    ]


@router.get("", response_model=list[FeatureRead], summary="List a project's features", responses=NOT_FOUND)
def list_features(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return _read(session, service.list_features(session, project_id))
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.post(
    "",
    response_model=FeatureRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a feature",
    responses={**NOT_FOUND, **NAME_TAKEN},
)
def add_feature(project_id: DbId, data: FeatureCreate, session: Session = Depends(get_session)):
    """Names are unique within a project (case-insensitive). The new feature goes last."""
    try:
        return _read(session, [service.add_feature(session, project_id, data.name)])[0]
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.FeatureNameTakenError:
        raise _name_taken(data.name)


@router.put(
    "/order",
    response_model=list[FeatureRead],
    summary="Set the order of the features",
    responses={**NOT_FOUND, 422: {"description": "The list is not exactly the project's features"}},
)
def reorder_features(project_id: DbId, data: FeatureOrder, session: Session = Depends(get_session)):
    """Send every feature id of the project once, in the order they should be shown."""
    try:
        return _read(session, service.reorder_features(session, project_id, data.ids))
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except service.FeatureOrderError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))


@router.patch(
    "/{feature_id}", response_model=FeatureRead, summary="Rename a feature", responses={**NOT_FOUND, **NAME_TAKEN}
)
def rename_feature(project_id: DbId, feature_id: DbId, data: FeatureUpdate, session: Session = Depends(get_session)):
    try:
        return _read(session, [service.rename_feature(session, project_id, feature_id, data.name)])[0]
    except (ProjectNotFoundError, service.FeatureNotFoundError) as error:
        raise _not_found(error)
    except service.FeatureNameTakenError:
        raise _name_taken(data.name)


@router.delete(
    "/{feature_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a feature",
    responses={**NOT_FOUND, 409: {"description": "A project always keeps at least one feature"}},
)
def delete_feature(project_id: DbId, feature_id: DbId, session: Session = Depends(get_session)):
    """Nothing is lost: the feature's requirements and files move to the project's first remaining feature."""
    try:
        service.delete_feature(session, project_id, feature_id)
    except (ProjectNotFoundError, service.FeatureNotFoundError) as error:
        raise _not_found(error)
    except service.LastFeatureError:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A project must keep at least one feature.")
