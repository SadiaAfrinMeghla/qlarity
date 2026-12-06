"""Test cases, grouped in versioned sets, each linked to the scenario it tests.

A set is one version of a project's test cases (v1, v2 ...); the newest set is the current one. The design fields
(title, steps, expected result ...) are versioned: editing an approved set saves a new draft. The execution fields
(actual result, status, bug ticket, comment) are not: testers record results at any time without changing the
version or the approval, and a new version carries the results over.

Each case keeps its scenario's code and a snapshot of the scenario's title and requirement codes, so a changed or
deleted scenario is detected, never silently followed. The set records the scenario set it was built on (its
baseline).
"""

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import JSON, UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now
from .scenario import Priority
from .test_plan import PlanStatus


class ExecutionStatus(str, Enum):
    NOT_TESTED = "Not tested"
    PASSED = "Passed"
    PASSED_WITH_NOTES = "Passed with notes"
    PARTIAL_PASSED = "Partial passed"
    FAILED = "Failed"
    BLOCKED = "Blocked"


class Automation(str, Enum):
    YES = "Yes"
    NO = "No"
    CANDIDATE = "Candidate"


class TestCaseSet(SQLModel, table=True):
    __tablename__ = "test_case_sets"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    version: int  # 1, 2, 3 ... within the project
    status: PlanStatus = PlanStatus.DRAFT  # Draft or Approved, the same as a plan
    warnings: list[str] = Field(default_factory=list, sa_type=JSON)  # coverage gaps found when it was made
    provider: str = ""  # "gemini", or "manual" when a person edited an approved set
    model: str = ""
    # The baseline: the approved scenario set these cases were built on.
    scenario_set_id: int | None = Field(default=None, foreign_key="scenario_sets.id", ondelete="SET NULL")
    built_from: list[dict[str, Any]] = Field(default_factory=list, sa_type=JSON)  # what it was made from
    # The features whose test cases a person approved in this version (see ScenarioSet.approved_features).
    approved_features: list[int] = Field(default_factory=list, sa_type=JSON, sa_column_kwargs={"server_default": "[]"})
    # {scenario code: [feature id, fingerprint]} for the scenarios each feature's cases were made or reviewed on.
    # Kept per feature, so making one feature's cases never hides a change in another feature's scenarios.
    scenario_prints: dict[str, list[Any]] = Field(
        default_factory=dict, sa_type=JSON, sa_column_kwargs={"server_default": "{}"}
    )
    created_at: datetime = Field(default_factory=utc_now)
    approved_at: datetime | None = None


class TestCase(SQLModel, table=True):
    __tablename__ = "test_cases"
    __table_args__ = (UniqueConstraint("set_id", "code"),)
    __test__ = False

    id: int | None = Field(default=None, primary_key=True)
    set_id: int = Field(foreign_key="test_case_sets.id", ondelete="CASCADE", index=True)
    code: str = Field(max_length=20)  # TC-001

    # The link: the scenario's code, plus a snapshot of its title and requirement codes when the link was made.
    scenario_code: str = Field(max_length=20, index=True)  # TS-003, or "" for an imported case not linked yet
    scenario_title: str = ""
    requirement_codes: list[str] = Field(default_factory=list, sa_type=JSON)  # ["REQ-001"]; the RTM counts by these
    # An imported case is not linked yet (scenario_code ""), so its feature is kept here. A linked case leaves it
    # empty: its feature comes from its scenario's requirements.
    feature_id: int | None = Field(default=None, foreign_key="features.id", ondelete="SET NULL", index=True)

    # Design: versioned.
    title: str
    preconditions: str = ""
    test_data: str = ""
    steps: str = ""  # numbered lines: "1. ...\n2. ..."
    expected_result: str = ""
    priority: Priority = Priority.MEDIUM
    automation: Automation = Automation.NO
    # The format's extra columns, by column name ({"Module / Pages": "Rotating Globe", "Admin / User": "Admin"}).
    fields: dict[str, str] = Field(default_factory=dict, sa_type=JSON, sa_column_kwargs={"server_default": "{}"})

    # Execution: recorded by testers; never changes the version or the approval.
    actual_result: str = ""
    execution_status: ExecutionStatus = ExecutionStatus.NOT_TESTED
    bug_ticket: str = ""
    comment: str = ""
    executed_at: datetime | None = None
