"""What the API takes and sends for test case formats.

The service checks the rules (names, roles, needed columns) and explains what is wrong in plain words, so these
models only fix the shape.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal[
    "id",
    "feature",
    "requirement",
    "scenario",
    "title",
    "steps",
    "expected",
    "preconditions",
    "test_data",
    "priority",
    "automation",
    "ai",
    "actual",
    "status",
    "bug",
    "comment",
    "tester",
    "fixed",
]


class FormatColumn(BaseModel):
    name: str = Field(max_length=200)
    role: Role
    values: list[str] = Field(default_factory=list, max_length=100)  # allowed values (a dropdown), if any
    value: str = Field(default="", max_length=400)  # for a "fixed" column: the same value on every row
    group: bool = False  # merged over the rows of one group, like "Module / Pages"
    width: float = 18.0


class TestCaseFormatWrite(BaseModel):
    __test__ = False

    name: str = Field(max_length=200)
    columns: list[FormatColumn] = Field(max_length=100)
    id_prefix: str = Field(default="TC-", max_length=40)
    id_digits: int = 3
    numbering: Literal["per_feature", "project"] = "per_feature"
    examples: list[dict[str, str]] = Field(default_factory=list, max_length=10)
    style: dict[str, Any] = Field(default_factory=dict)
    source: str = Field(default="", max_length=400)


class TestCaseFormatUpdate(BaseModel):
    __test__ = False

    name: str | None = Field(default=None, max_length=200)
    columns: list[FormatColumn] | None = Field(default=None, max_length=100)
    id_prefix: str | None = Field(default=None, max_length=40)
    id_digits: int | None = None
    numbering: Literal["per_feature", "project"] | None = None
    examples: list[dict[str, str]] | None = Field(default=None, max_length=10)
    style: dict[str, Any] | None = None


class TestCaseFormatRead(BaseModel):
    __test__ = False
    model_config = ConfigDict(from_attributes=True)

    id: int | None  # None for the built-in default and for a preview that is not saved yet
    name: str
    columns: list[FormatColumn]
    id_prefix: str
    id_digits: int
    numbering: str
    examples: list[dict[str, str]]
    style: dict[str, Any]
    source: str
    status_map: dict[str, str] = {}  # {the team's status label: Qlarity's status}
    created_at: datetime | None = None
    updated_at: datetime | None = None


class FormatPreview(BaseModel):
    sheets: list[str]  # every sheet in the file, to pick another
    sheet: str  # the sheet read
    rows: int  # test case rows found under the header
    format: TestCaseFormatRead
