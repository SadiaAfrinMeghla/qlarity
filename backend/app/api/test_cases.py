"""Test case endpoints: /api/projects/{project_id}/test-cases."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, Response, UploadFile, status
from pydantic import ValidationError
from sqlmodel import Session

from ..ai import base
from ..ai.factory import get_provider
from ..db.session import get_session
from ..schemas.test_case import (
    ImportPlan,
    ImportPreviewRead,
    ImportResultRead,
    ResultIn,
    TestCaseIn,
    TestCaseSetRead,
    TestCaseUpdate,
    TestCaseVersionRead,
)
from ..services import test_case_export, test_case_import
from ..services import test_cases as service
from ..services.features import FeatureNotFoundError
from ..services.projects import ProjectNotFoundError
from .ai import ai_error
from .blocked import AcceptWarnings, conflict

FeatureId = Annotated[int | None, Query(ge=1, le=2**63 - 1, description="Only this feature; empty: all features")]

router = APIRouter(prefix="/api/projects/{project_id}/test-cases", tags=["Test cases"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id
Code = Annotated[str, Path(max_length=20)]
NOT_FOUND = {404: {"description": "Project, test case set or test case not found"}}
BLOCKED = {409: {"description": "Not allowed right now; the message says why"}}
INVALID = {422: {"description": "Invalid data, or an unknown scenario code"}}
AI_ERRORS = {
    429: {"description": "AI quota used up"},
    502: {"description": "AI rejected the key or gave a bad answer"},
    503: {"description": "AI not configured, busy or unreachable"},
}
NOT_FOUND_ERRORS = (ProjectNotFoundError, service.TestCaseSetNotFoundError, service.TestCaseNotFoundError)


def _http(error: Exception) -> HTTPException:
    """Turn a service error into the right HTTP error. Messages are already safe to show."""
    if isinstance(error, ProjectNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if isinstance(error, service.TestCaseSetNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail="This project has no test cases yet.")
    if isinstance(error, service.TestCaseNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Test case {error} not found.")
    if isinstance(error, service.TestCaseInvalidError):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))
    return conflict(error)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_IMPORT_BYTES = 10 * 1024 * 1024


def _excel(file: UploadFile) -> bytes:
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The file is larger than 10 MB.")
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Upload an Excel file (.xlsx). In Google Sheets: File > Download > .xlsx.",
        )
    return data


@router.post(
    "/import/preview",
    response_model=ImportPreviewRead,
    summary="Preview an import of existing test cases from Excel",
    responses={**NOT_FOUND, **INVALID},
)
def import_preview(project_id: DbId, file: UploadFile = File(...), session: Session = Depends(get_session)):
    """One sheet per feature: each sheet's feature (same name, or a new one), rows and examples, each column's
    guessed role and each status label's meaning. Saves nothing and never calls the AI."""
    data = _excel(file)
    try:
        return test_case_import.preview(session, project_id, data)
    except ProjectNotFoundError as error:
        raise _http(error)
    except test_case_import.ImportInvalidError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))


@router.post(
    "/import",
    response_model=ImportResultRead,
    status_code=status.HTTP_201_CREATED,
    summary="Import existing test cases from Excel",
    responses={**NOT_FOUND, **INVALID},
)
def import_cases(
    project_id: DbId,
    file: UploadFile = File(...),
    plan: str = Form(..., description='JSON: {"columns": {name: role}, "sheets": [{"sheet", "include", '
                                      '"feature_id" or "new_feature", "replace"}]}'),
    session: Session = Depends(get_session),
):  # fmt: skip
    """Saves a new Draft version: the imported cases are not linked to scenarios, keep their feature and results,
    and get new TC codes (the original ID is kept as an extra column). Approve each feature as usual."""
    data = _excel(file)
    try:
        chosen = ImportPlan.model_validate_json(plan).model_dump()
    except ValidationError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The import plan is not valid.")
    try:
        case_set, summary = test_case_import.run(session, project_id, data, chosen)
    except ProjectNotFoundError as error:
        raise _http(error)
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except test_case_import.ImportInvalidError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))
    return {"summary": summary, "test_cases": service.describe(session, case_set)}


@router.get(
    "/export.xlsx",
    summary="Download the test cases as Excel, in the project's format",
    responses=NOT_FOUND,
    response_class=Response,
)
def export_xlsx(project_id: DbId, session: Session = Depends(get_session)):
    """The latest version, laid out in the project's test case format: one sheet per feature when its IDs are
    numbered per feature, with the format's columns, header look, merged grouping cells and dropdowns."""
    try:
        content, filename = test_case_export.export(session, project_id)
    except NOT_FOUND_ERRORS as error:
        raise _http(error)
    return Response(content, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post(
    "",
    response_model=TestCaseSetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generate test cases with the AI",
    responses={**NOT_FOUND, **BLOCKED, **AI_ERRORS},
)
def generate(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Built from the test scenarios (all, or one feature's). Unapproved or out-of-date scenarios give a 409 with
    `warnings`; send `accept_warnings=true` to go ahead (flexible mode). Guided mode blocks. Uses one AI request per
    8 scenarios. With `feature_id`, only that feature's test cases are replaced; the others keep their results."""
    try:
        service.check_ready(session, project_id, accept_warnings, feature_id)  # gates before the AI is loaded
        provider = get_provider()
        case_set = service.generate(session, project_id, provider, accept_warnings, feature_id)
        return service.describe(session, case_set)
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (ProjectNotFoundError, service.TestCaseBlockedError) as error:
        raise _http(error)
    except base.AIError as error:
        raise ai_error(error)


@router.get("", response_model=TestCaseSetRead, summary="Get the current test cases", responses=NOT_FOUND)
def current(project_id: DbId, session: Session = Depends(get_session)):
    """Each scenario link is checked against today's scenarios; `review_reasons` says what changed."""
    try:
        return service.describe(session, service.latest_set(session, project_id))
    except NOT_FOUND_ERRORS as error:
        raise _http(error)


@router.get("/versions", response_model=list[TestCaseVersionRead], summary="List every version", responses=NOT_FOUND)
def versions(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.versions(session, project_id)
    except ProjectNotFoundError as error:
        raise _http(error)


@router.post(
    "/items",
    response_model=TestCaseSetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a test case by hand",
    responses={**NOT_FOUND, **INVALID},
)
def add(project_id: DbId, data: TestCaseIn, session: Session = Depends(get_session)):
    """Gets the next TC code. Editing an approved set keeps it and saves the change as a new draft version."""
    try:
        return service.describe(session, service.add_case(session, project_id, data.model_dump()))
    except (*NOT_FOUND_ERRORS, service.TestCaseInvalidError) as error:
        raise _http(error)


@router.patch(
    "/items/{code}", response_model=TestCaseSetRead, summary="Edit a test case", responses={**NOT_FOUND, **INVALID}
)
def update(project_id: DbId, code: Code, data: TestCaseUpdate, session: Session = Depends(get_session)):
    """Send only the design fields that change. Re-saving `scenario_code` refreshes its snapshot."""
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    try:
        return service.describe(session, service.update_case(session, project_id, code, changes))
    except (*NOT_FOUND_ERRORS, service.TestCaseInvalidError) as error:
        raise _http(error)


@router.delete("/items/{code}", response_model=TestCaseSetRead, summary="Delete a test case", responses=NOT_FOUND)
def delete(project_id: DbId, code: Code, session: Session = Depends(get_session)):
    try:
        return service.describe(session, service.delete_case(session, project_id, code))
    except NOT_FOUND_ERRORS as error:
        raise _http(error)


@router.put("/items/{code}/result", response_model=TestCaseSetRead, summary="Record a test result", responses=NOT_FOUND)
def record_result(project_id: DbId, code: Code, data: ResultIn, session: Session = Depends(get_session)):
    """Saved on the current version in place: it never makes a new version or clears the approval."""
    try:
        return service.describe(session, service.record_result(session, project_id, code, data.model_dump()))
    except NOT_FOUND_ERRORS as error:
        raise _http(error)


@router.post(
    "/review", response_model=TestCaseSetRead, summary="Mark the test cases as reviewed after a change",
    responses={**NOT_FOUND, **BLOCKED},
)  # fmt: skip
def mark_reviewed(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Confirms the cases still hold for the current scenarios. Every scenario link must be OK first."""
    try:
        return service.describe(session, service.mark_reviewed(session, project_id, accept_warnings, feature_id))
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (*NOT_FOUND_ERRORS, service.TestCaseBlockedError) as error:
        raise _http(error)


@router.post(
    "/approval", response_model=TestCaseSetRead, summary="Approve the current test cases",
    responses={**NOT_FOUND, **BLOCKED},
)  # fmt: skip
def approve(
    project_id: DbId,
    accept_warnings: AcceptWarnings = False,
    feature_id: FeatureId = None,
    session: Session = Depends(get_session),
):
    """Approves every feature's test cases, or only one feature's (`feature_id`). The version counts as Approved
    when every feature in it is approved."""
    try:
        return service.describe(session, service.approve(session, project_id, accept_warnings, feature_id))
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That feature does not exist.")
    except (*NOT_FOUND_ERRORS, service.TestCaseBlockedError) as error:
        raise _http(error)
