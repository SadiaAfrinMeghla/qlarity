"""Test scenarios, grouped in versioned sets, and their links to requirements.

A set is one version of a project's scenarios (v1, v2 ...); the newest set is the current one. Each link keeps the
requirement's code and a snapshot of its title, so a changed or deleted requirement is detected, never silently
followed. The set also records the plan and the requirements approval it was built on (its baseline).
"""

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import JSON, UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now
from .test_plan import PlanStatus


class ScenarioType(str, Enum):
    POSITIVE = "Positive"
    NEGATIVE = "Negative"
    BOUNDARY = "Boundary"
    EDGE_CASE = "Edge Case"


class Priority(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ScenarioSet(SQLModel, table=True):
    __tablename__ = "scenario_sets"
    __table_args__ = (UniqueConstraint("project_id", "version"),)

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    version: int  # 1, 2, 3 ... within the project
    status: PlanStatus = PlanStatus.DRAFT  # Draft or Approved, the same as a plan
    warnings: list[str] = Field(default_factory=list, sa_type=JSON)  # coverage gaps found when it was made
    provider: str = ""  # "gemini", or "manual" when a person edited an approved set
    model: str = ""
    # The baseline: which approved plan and which requirements approval this set was built on.
    plan_id: int | None = Field(default=None, foreign_key="test_plans.id", ondelete="SET NULL")
    requirements_approved_at: datetime | None = None
    # {requirement code: fingerprint} when this set was made or last reviewed; see services/fingerprints.py.
    requirement_fingerprints: dict[str, str] = Field(
        default_factory=dict, sa_type=JSON, sa_column_kwargs={"server_default": "{}"}
    )
    built_from: list[dict[str, Any]] = Field(default_factory=list, sa_type=JSON)  # what it was made from
    # The features whose scenarios a person approved in this version. The set's status is Approved when every
    # feature with scenarios is in this list; a new version keeps the approvals of the features it did not change.
    approved_features: list[int] = Field(default_factory=list, sa_type=JSON, sa_column_kwargs={"server_default": "[]"})
    created_at: datetime = Field(default_factory=utc_now)
    approved_at: datetime | None = None


class Scenario(SQLModel, table=True):
    __tablename__ = "scenarios"
    __table_args__ = (UniqueConstraint("set_id", "code"),)

    id: int | None = Field(default=None, primary_key=True)
    set_id: int = Field(foreign_key="scenario_sets.id", ondelete="CASCADE", index=True)
    code: str = Field(max_length=20)  # TS-001
    module: str = "General"
    title: str
    description: str = ""
    type: ScenarioType = ScenarioType.POSITIVE
    priority: Priority = Priority.MEDIUM


class ScenarioRequirement(SQLModel, table=True):
    """One link from a scenario to a requirement it covers, with a snapshot of that requirement."""

    __tablename__ = "scenario_requirements"
    __table_args__ = (UniqueConstraint("scenario_id", "requirement_code"),)

    id: int | None = Field(default=None, primary_key=True)
    scenario_id: int = Field(foreign_key="scenarios.id", ondelete="CASCADE", index=True)
    requirement_code: str = Field(max_length=20, index=True)  # REQ-002: what people see; the RTM counts by it
    requirement_title: str = ""  # the title when the link was made, to word the "changed" message
    # The requirement's fingerprint when the link was made or last saved. Empty on links older than fingerprints,
    # which fall back to comparing titles.
    requirement_fingerprint: str = Field(default="", sa_column_kwargs={"server_default": ""})
