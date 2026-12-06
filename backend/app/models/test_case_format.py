"""Test case formats: the team's own test case layout (columns, IDs, values, look), shared by every project.

A format is usually read from the team's Excel sheet. Each column has a role saying who fills it and where its
value lives: the app (the ID, requirement and scenario codes), the AI (title, steps, expected result and any
extra column such as "Module / Pages"), or the tester (actual result, status, remarks). A project that picks no
format uses the industry-standard default (services/test_case_formats.DEFAULT).
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now


class TestCaseFormat(SQLModel, table=True):
    __tablename__ = "test_case_formats"
    __table_args__ = (UniqueConstraint("name"),)
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=80)
    # [{"name": "Test ID", "role": "id", "values": [...], "value": "", "width": 21.5}, ...] in sheet order
    columns: list[dict[str, Any]] = Field(default_factory=list, sa_type=JSON)
    id_prefix: str = "TC-"  # IDs look like TC-001
    id_digits: int = 3
    numbering: str = "per_feature"  # "per_feature": each feature starts at 1 (one sheet per feature); or "project"
    # Up to 3 example rows from the team's sheet ({column name: text}), so the AI copies the team's style.
    examples: list[dict[str, str]] = Field(default_factory=list, sa_type=JSON)
    # How the sheet looks: title banner above the header, header colours and font. Used by the Excel export.
    style: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    source: str = ""  # the file and sheet it was read from, e.g. "Test_Cases.xlsx / Global Presence"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
