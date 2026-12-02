"""Requirement file endpoints: /api/projects/{project_id}/files."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Path, UploadFile, status
from sqlmodel import Session

from ..core.config import MAX_UPLOAD_BYTES
from ..db.session import get_session
from ..schemas.requirement_file import RequirementFileRead, RequirementFileText
from ..services import requirement_files as service
from ..services import uploads
from ..services.projects import ProjectNotFoundError

router = APIRouter(prefix="/api/projects/{project_id}/files", tags=["Requirement files"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id

NOT_FOUND = {404: {"description": "Project or file not found"}}
UPLOAD_ERRORS = {
    413: {"description": "File is over 20 MB"},
    415: {"description": "Only PDF, DOCX and TXT files are supported"},
    422: {"description": "File is empty or is not really the type its name says"},
}


def _not_found(error: Exception) -> HTTPException:
    what = "Project" if isinstance(error, ProjectNotFoundError) else "File"
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"{what} not found.")


def _upload_error(error: uploads.UploadError) -> HTTPException:
    code = {
        uploads.UnsupportedFileTypeError: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        uploads.FileTooLargeError: status.HTTP_413_CONTENT_TOO_LARGE,
    }.get(type(error), status.HTTP_422_UNPROCESSABLE_CONTENT)
    return HTTPException(code, detail=str(error))


@router.get("", response_model=list[RequirementFileRead], summary="List a project's files", responses=NOT_FOUND)
def list_files(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.list_files(session, project_id)
    except ProjectNotFoundError as error:
        raise _not_found(error)


@router.post(
    "",
    response_model=RequirementFileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a requirement file",
    responses={**NOT_FOUND, **UPLOAD_ERRORS},
)
def upload_file(project_id: DbId, file: UploadFile = File(...), session: Session = Depends(get_session)):
    """PDF, DOCX or TXT, up to 20 MB. A file with the same name in this project is replaced."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)  # never read more than one byte past the limit
    try:
        return service.add_file(session, project_id, file.filename, data)
    except ProjectNotFoundError as error:
        raise _not_found(error)
    except uploads.UploadError as error:
        raise _upload_error(error)


@router.get(
    "/{file_id}/text", response_model=RequirementFileText, summary="Get the text read from a file", responses=NOT_FOUND
)
def get_text(project_id: DbId, file_id: DbId, session: Session = Depends(get_session)):
    try:
        f = service.get_file(session, project_id, file_id)
    except (ProjectNotFoundError, service.RequirementFileNotFoundError) as error:
        raise _not_found(error)
    return RequirementFileText(id=f.id, filename=f.filename, status=f.status, text=f.extracted_text)


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a file", responses=NOT_FOUND)
def delete_file(project_id: DbId, file_id: DbId, session: Session = Depends(get_session)):
    try:
        service.delete_file(session, project_id, file_id)
    except (ProjectNotFoundError, service.RequirementFileNotFoundError) as error:
        raise _not_found(error)
