"""Project table: one row per QA project."""

from datetime import UTC, date, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class ProjectStatus(str, Enum):
    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    ON_HOLD = "On Hold"
    COMPLETED = "Completed"


class Project(SQLModel, table=True):
    __tablename__ = "projects"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, unique=True, index=True)
    description: str = ""
    client: str = ""
    project_type: str = "Web application"
    start_date: date | None = None
    status: ProjectStatus = ProjectStatus.NOT_STARTED
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    requirements_approved_at: datetime | None = None  # set when a person approves; cleared when anything changes
    # "flexible": the app warns about unapproved inputs and lets you go on. "guided": it blocks instead.
    workflow_mode: str = "flexible"
    # The highest REQ number ever issued. Only goes up, so a retired code is never given to a new requirement.
    requirement_counter: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    # The team's test case layout; None uses the industry-standard default.
    test_case_format_id: int | None = Field(default=None, foreign_key="test_case_formats.id", ondelete="SET NULL")
    # Set for a run of one sidebar tool used on its own ("plan", "test_cases" ...): kept in that tool's history and
    # not listed as a project. None: a normal project. "Move into a project" clears it.
    tool: str | None = Field(default=None, max_length=20)
