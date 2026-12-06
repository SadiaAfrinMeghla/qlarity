"""Test case format endpoints: /api/test-case-formats. Formats are shared by every project.

A format is read from the team's Excel sheet (preview), checked and corrected by a person, then saved. A project
picks one in its settings (test_case_format_id); without one it uses the industry-standard default.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, UploadFile, status
from sqlmodel import Session

from ..db.session import get_session
from ..schemas.test_case_format import (
    FormatPreview,
    TestCaseFormatRead,
    TestCaseFormatUpdate,
    TestCaseFormatWrite,
)
from ..services import test_case_formats as service

router = APIRouter(prefix="/api/test-case-formats", tags=["Test case formats"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
MAX_SHEET_BYTES = 10 * 1024 * 1024

NOT_FOUND = {404: {"description": "Format not found"}}
NAME_TAKEN = {409: {"description": "A format with this name already exists"}}
INVALID = {422: {"description": "The format or the file cannot be used; detail says why"}}


def _read(found: Any) -> dict[str, Any]:
    data = found if isinstance(found, dict) else found.model_dump()
    return {**data, "status_map": service.status_map(data)}


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Test case format not found.")


def _name_taken(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=f'A format named "{error}" already exists.')


def _invalid(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))


@router.get("", response_model=list[TestCaseFormatRead], summary="List test case formats")
def list_formats(session: Session = Depends(get_session)):
    return [_read(found) for found in service.list_formats(session)]


@router.get("/default", response_model=TestCaseFormatRead, summary="The industry-standard format")
def default_format():
    """Used by every project that has not picked a format of its own."""
    return _read(service.DEFAULT)


@router.post("/preview", response_model=FormatPreview, summary="Read a format from an Excel sheet", responses=INVALID)
def preview(file: UploadFile = File(...), sheet: str | None = Form(default=None)):
    """Reads columns, roles, dropdown values, the ID style, example rows and the header's look. Saves nothing and
    never calls the AI. sheet: which sheet to read (default: the first)."""
    data = file.file.read(MAX_SHEET_BYTES + 1)
    if len(data) > MAX_SHEET_BYTES:
        raise _invalid(ValueError("The file is larger than 10 MB."))
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise _invalid(ValueError("Upload an Excel file (.xlsx). In Google Sheets: File > Download > .xlsx."))
    try:
        found = service.read_excel(data, file.filename or "format.xlsx", sheet or None)
    except service.FormatInvalidError as error:
        raise _invalid(error)
    return {**found, "format": _read(found["format"])}


@router.get("/{format_id}", response_model=TestCaseFormatRead, summary="Get a format", responses=NOT_FOUND)
def get_format(format_id: DbId, session: Session = Depends(get_session)):
    try:
        return _read(service.get_format(session, format_id))
    except service.FormatNotFoundError:
        raise _not_found()


@router.post(
    "",
    response_model=TestCaseFormatRead,
    status_code=status.HTTP_201_CREATED,
    summary="Save a format",
    responses={**NAME_TAKEN, **INVALID},
)
def create_format(data: TestCaseFormatWrite, session: Session = Depends(get_session)):
    try:
        return _read(service.create_format(session, data.model_dump()))
    except service.FormatInvalidError as error:
        raise _invalid(error)
    except service.FormatNameTakenError as error:
        raise _name_taken(error)


@router.patch(
    "/{format_id}",
    response_model=TestCaseFormatRead,
    summary="Change a format",
    responses={**NOT_FOUND, **NAME_TAKEN, **INVALID},
)
def update_format(format_id: DbId, data: TestCaseFormatUpdate, session: Session = Depends(get_session)):
    try:
        return _read(service.update_format(session, format_id, data.model_dump(exclude_none=True)))
    except service.FormatNotFoundError:
        raise _not_found()
    except service.FormatInvalidError as error:
        raise _invalid(error)
    except service.FormatNameTakenError as error:
        raise _name_taken(error)


@router.delete("/{format_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a format", responses=NOT_FOUND)
def delete_format(format_id: DbId, session: Session = Depends(get_session)):
    """Projects that used it go back to the industry-standard format. Their test cases are kept."""
    try:
        service.delete_format(session, format_id)
    except service.FormatNotFoundError:
        raise _not_found()
