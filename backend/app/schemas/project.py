"""Shapes of project data going in and out of the API."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, field_validator

from ..models.project import ProjectStatus

# Invisible characters that str.strip() keeps: zero-width space/joiners, word joiner, BOM.
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿"))


def _drop_invisible(value):
    """Remove invisible characters, then trim, so a name can't look blank but still count as filled in."""
    return value.translate(_INVISIBLE).strip() if isinstance(value, str) else value


ProjectName = Annotated[
    str,
    BeforeValidator(_drop_invisible),
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
WorkflowMode = Literal["flexible", "guided"]  # guided: the app blocks work on unapproved inputs; flexible: it warns


class ProjectCreate(BaseModel):
    """Fields accepted when creating a project. Only the name is required."""

    name: ProjectName = Field(examples=["Apex Checkout"])
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    client: ShortText = ""
    project_type: ShortText = "Web application"
    start_date: date | None = None
    status: ProjectStatus = ProjectStatus.NOT_STARTED
    workflow_mode: WorkflowMode = "flexible"


class ProjectUpdate(BaseModel):
    """Fields accepted when editing a project. Send only what changes."""

    name: ProjectName | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    client: ShortText | None = None
    project_type: ShortText | None = None
    start_date: date | None = None
    status: ProjectStatus | None = None
    workflow_mode: WorkflowMode | None = None
    test_case_format_id: int | None = Field(default=None, ge=1)  # null: the industry-standard format

    @field_validator("name", "status", "description", "client", "project_type", "workflow_mode")
    @classmethod
    def _not_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null. Leave it out to keep the current value.")
        return value


class ProjectRead(BaseModel):
    """A project as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    client: str
    project_type: str
    start_date: date | None
    status: ProjectStatus
    workflow_mode: WorkflowMode
    test_case_format_id: int | None = None  # the team's test case format; None uses the industry standard
    tool: str | None = None  # set for a run of one sidebar tool, kept in that tool's history; None: a project
    created_at: datetime
    updated_at: datetime
