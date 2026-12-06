"""Tool endpoints: /api/tools. Run one sidebar tool on its own, from a requirements document.

POST /api/tools/{tool}/runs reads the files or pasted text and runs every step the tool needs in one go (for
"test_cases": analysis, scenarios, then test cases), without approvals. The run is kept as a hidden project marked
with the tool: GET /api/projects lists it with its `tool`, and every project endpoint works on it.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, UploadFile, status
from pydantic import BaseModel, StringConstraints
from sqlmodel import Session

from ..ai import base
from ..core.config import MAX_UPLOAD_BYTES
from ..db.session import get_session
from ..schemas.project import ProjectRead
from ..services import analysis as analysis_service
from ..services import projects as project_service
from ..services import requirement_files, tools, uploads, workflow
from ..services import scenarios as scenario_service
from ..services import test_cases as test_case_service
from ..services import test_plans as plan_service
from . import analysis as analysis_api
from . import scenarios as scenarios_api
from . import test_cases as test_cases_api
from . import test_plans as test_plans_api
from .ai import ai_error

router = APIRouter(prefix="/api/tools", tags=["Tools"])

Tool = Literal["analysis", "clarify", "plan", "scenarios", "test_cases", "rtm"]
DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]
MAX_FILES = 10
KEPT = "What was done before this step is kept in the tool's history: open the run to see it or try again."


class ToolRunRead(BaseModel):
    project: ProjectRead  # the run, a hidden project marked with its tool
    steps: list[str]  # the steps that ran, in order


class MoveIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _invalid(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=message)


def _step(session: Session, step: str, project_id: int, pasted: str) -> None:
    """One step, with the provider looked up at call time (tests and the fake server replace it per agent)."""
    if step == "analysis":
        analysis_service.run_analysis(session, project_id, analysis_api.get_provider(), pasted)
    elif step == "plan":
        plan_service.generate(session, project_id, test_plans_api.get_provider(), "", True)
    elif step == "scenarios":
        scenario_service.generate(session, project_id, scenarios_api.get_provider(), True)
    else:
        test_case_service.generate(session, project_id, test_cases_api.get_provider(), True)


@router.post(
    "/{tool}/runs",
    response_model=ToolRunRead,
    status_code=status.HTTP_201_CREATED,
    summary="Run one tool on its own",
    responses={
        409: {"description": "A step could not go ahead; detail says why"},
        422: {"description": "No input, an unreadable file or an unknown format"},
        429: {"description": "AI quota used up"},
        502: {"description": "AI rejected the key or gave a bad answer"},
        503: {"description": "AI not configured, busy or unreachable"},
    },
)
def run_tool(
    tool: Tool,
    files: list[UploadFile] = File(default=[]),
    pasted_text: str = Form(default="", max_length=200_000),
    name: str = Form(default="", max_length=110),
    test_case_format_id: int | None = Form(default=None, ge=1),
    session: Session = Depends(get_session),
):
    """Upload requirement files (PDF, DOCX or TXT) and/or paste text. One AI request per step, more for many test
    cases. If a later step fails, the earlier steps' results are kept as the run."""
    if len(files) > MAX_FILES:
        raise _invalid(f"Upload at most {MAX_FILES} files at a time.")
    read = [(f.filename, f.file.read(MAX_UPLOAD_BYTES + 1)) for f in files if f.filename]
    if not read and not pasted_text.strip():
        raise _invalid("Upload a requirements file or paste the requirements first.")
    source = ", ".join(name_ for name_, _ in read) or "pasted text"
    try:
        run = tools.create_run(session, tool, source, name, test_case_format_id)
    except tools.ToolInputError as error:
        raise _invalid(str(error))
    try:
        for filename, data in read:
            requirement_files.add_file(session, run.id, filename, data)
    except uploads.UploadError as error:
        project_service.delete_project(session, run.id)
        raise _invalid(str(error))

    done: list[str] = []
    for step in tools.TOOLS[tool][1]:
        try:
            _step(session, step, run.id, pasted_text)
        except (base.AIError, analysis_service.AnalysisInputError, workflow.BlockedError) as error:
            session.rollback()
            if isinstance(error, base.AIError):
                failed = ai_error(error)
            elif isinstance(error, analysis_service.AnalysisInputError):
                failed = _invalid(str(error))
            else:
                failed = HTTPException(status.HTTP_409_CONFLICT, detail=str(error))
            if not done:  # nothing to keep: the run disappears
                project_service.delete_project(session, run.id)
                raise failed
            raise HTTPException(failed.status_code, detail=f"{failed.detail} {KEPT}")
        done.append(step)
    session.refresh(run)
    return {"project": run, "steps": done}


@router.post(
    "/runs/{project_id}/move",
    response_model=ProjectRead,
    summary="Move a tool run into a project",
    responses={404: {"description": "No such run"}, 409: {"description": "The name is taken"}},
)
def move(project_id: DbId, data: MoveIn, session: Session = Depends(get_session)):
    """The run becomes a normal project under this name, with everything made so far."""
    try:
        return tools.move_into_project(session, project_id, data.name)
    except (project_service.ProjectNotFoundError, tools.NotAToolRunError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="That tool run does not exist.")
    except project_service.ProjectNameTakenError:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f'A project named "{data.name}" already exists.')
