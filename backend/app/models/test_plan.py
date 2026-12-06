"""QA test plans. Every generation or edit makes a new version; the newest version is the current plan."""

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import JSON, UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now


class PlanStatus(str, Enum):
    DRAFT = "Draft"
    APPROVED = "Approved"


class TestPlan(SQLModel, table=True):
    __tablename__ = "test_plans"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    version: int  # 1, 2, 3 ... within the project
    sections: list[dict[str, Any]] = Field(sa_type=JSON)  # [{"key", "title", "body"}] in a fixed order
    warnings: list[str] = Field(default_factory=list, sa_type=JSON)  # e.g. unknown requirement codes
    notes: str = ""  # the planning notes the QA team gave
    status: PlanStatus = PlanStatus.DRAFT
    provider: str = ""  # "gemini", or "manual" when a person edited it
    model: str = ""
    # When the requirements were approved at the time this plan was made. If the requirements are approved
    # again later, this no longer matches, and the plan needs review.
    requirements_approved_at: datetime | None = None
    # {requirement code: fingerprint} when this plan was made; see services/fingerprints.py.
    requirement_fingerprints: dict[str, str] = Field(
        default_factory=dict, sa_type=JSON, sa_column_kwargs={"server_default": "{}"}
    )
    # What it was made from, as a list of {type, id, version, approved}; see services/built_from.py.
    built_from: list[dict[str, Any]] = Field(default_factory=list, sa_type=JSON)
    created_at: datetime = Field(default_factory=utc_now)
    approved_at: datetime | None = None
