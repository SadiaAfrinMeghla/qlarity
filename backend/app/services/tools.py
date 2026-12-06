"""Sidebar tools used on their own: one document in, one result out, without the project flow.

A QA engineer may only need a test plan, or only test cases, from a requirements document. A tool run is kept as a
hidden project marked with its tool (projects.tool), so it reuses every agent, editor and export, and stays in that
tool's history instead of the Projects list. It never asks for approvals: each step goes ahead on the previous
step's draft. "Move into a project" turns a run into a normal project when the work grows.
"""

from sqlmodel import Session

from ..models.project import Project, utc_now
from ..models.test_case_format import TestCaseFormat
from . import features
from .projects import ProjectNameTakenError, _check_name_free, get_project

# tool -> (name shown, the steps it runs in order)
TOOLS: dict[str, tuple[str, tuple[str, ...]]] = {
    "analysis": ("Requirement Analysis", ("analysis",)),
    "clarify": ("Clarifications", ("analysis",)),
    "plan": ("QA Test Plan", ("analysis", "plan")),
    "scenarios": ("Test Scenarios", ("analysis", "scenarios")),
    "test_cases": ("Test Cases", ("analysis", "scenarios", "test_cases")),
    "rtm": ("RTM", ("analysis", "scenarios", "test_cases")),
}


class ToolInputError(Exception):
    """The request cannot be run. str(error) is safe to show to the user."""


class NotAToolRunError(Exception):
    """The project is a normal project, not a tool run."""


def run_name(session: Session, tool: str, source: str, name: str = "") -> str:
    """The name a run is kept under: the one sent, or e.g. "QA Test Plan · login.pdf", numbered if taken."""
    label = TOOLS[tool][0]
    base = (name.strip() or f"{label} · {source[:50]}")[:110]  # the app sends a name with the person's local time
    found, number = base, 2
    while True:
        try:
            _check_name_free(session, found)
            return found
        except ProjectNameTakenError:
            found, number = f"{base} ({number})", number + 1


def create_run(session: Session, tool: str, source: str, name: str = "", format_id: int | None = None) -> Project:
    """A hidden project for one run of a tool, in flexible mode so no step waits for an approval."""
    if format_id is not None and session.get(TestCaseFormat, format_id) is None:
        raise ToolInputError("That test case format does not exist.")
    run = Project(
        name=run_name(session, tool, source, name),
        description=f"Made with the {TOOLS[tool][0]} tool from {source[:200]}.",
        workflow_mode="flexible",
        tool=tool,
        test_case_format_id=format_id,
    )
    session.add(run)
    session.commit()
    features.default_feature(session, run.id)
    session.commit()
    session.refresh(run)
    return run


def move_into_project(session: Session, project_id: int, name: str) -> Project:
    """Turn a run into a normal project, listed with the others, under a name the person picks."""
    run = get_project(session, project_id)
    if run.tool is None:
        raise NotAToolRunError(project_id)
    _check_name_free(session, name, exclude_id=project_id)  # raises ProjectNameTakenError
    run.name, run.tool, run.updated_at = name, None, utc_now()
    session.add(run)
    session.commit()
    session.refresh(run)
    return run
