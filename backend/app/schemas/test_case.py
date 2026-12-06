"""What the test case API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from ..models.scenario import Priority
from ..models.test_case import Automation, ExecutionStatus
from ..models.test_plan import PlanStatus
from .built_from import BuiltFromRead
from .test_case_format import TestCaseFormatRead

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class TestCaseIn(BaseModel):
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class

    scenario_code: Code
    title: Title
    preconditions: Text = ""
    test_data: Text = ""
    steps: Required  # numbered lines: "1. ...\n2. ..."
    expected_result: Required
    priority: Priority = Priority.MEDIUM
    automation: Automation = Automation.NO
    fields: dict[str, str] = Field(default_factory=dict, max_length=30)  # the format's extra columns


class TestCaseUpdate(BaseModel):
    """Send only the design fields that change. Results have their own endpoint."""

    __test__ = False

    scenario_code: Code | None = None
    title: Title | None = None
    preconditions: Text | None = None
    test_data: Text | None = None
    steps: Required | None = None
    expected_result: Required | None = None
    priority: Priority | None = None
    automation: Automation | None = None
    fields: dict[str, str] | None = Field(default=None, max_length=30)  # merged in; an empty value removes one


class ResultIn(BaseModel):
    """A tester's result. It never changes the version or the approval."""

    status: ExecutionStatus
    actual_result: Text = ""
    bug_ticket: Short = ""
    comment: Text = ""
    fields: dict[str, str] = Field(default_factory=dict, max_length=30)  # the tester's extra columns


class ScenarioLinkRead(BaseModel):
    code: str
    title: str  # the scenario's title when the link was made
    requirement_codes: list[str]  # the scenario's requirement codes when the link was made
    state: Literal["ok", "changed", "missing", "none"]  # compared with today's scenarios; none: not linked
    current_title: str
    current_requirement_codes: list[str]


class TestCaseRead(BaseModel):
    __test__ = False

    code: str
    display_id: str = ""  # the ID in the project's format (per feature numbering starts again at 1)
    scenario: ScenarioLinkRead
    feature_id: int | None  # its scenario's feature
    requirement_codes: list[str]
    title: str
    preconditions: str
    test_data: str
    steps: str
    expected_result: str
    priority: Priority
    automation: Automation
    actual_result: str
    execution_status: ExecutionStatus
    bug_ticket: str
    comment: str
    executed_at: datetime | None
    fields: dict[str, str] = {}  # extra columns of the project's format, by column name


class TestCaseFeatureRead(BaseModel):
    """One feature's test cases in this version: each feature is approved and reviewed on its own."""

    __test__ = False

    feature_id: int
    name: str
    test_cases: int
    status: Literal["Draft", "Approved", "Not started"]
    needs_review: bool
    review_reasons: list[str]


class TestCaseSetRead(BaseModel):
    __test__ = False

    id: int
    version: int
    status: PlanStatus
    warnings: list[str]
    provider: str
    model: str
    created_at: datetime
    approved_at: datetime | None
    needs_review: bool
    review_reasons: list[str]  # plain sentences saying what changed
    built_from: list[BuiltFromRead]
    uncovered: list[str]  # scenario codes with no test case
    results: dict[str, int]  # how many cases have each execution status, every status listed
    approved_features: list[int] = []
    features: list[TestCaseFeatureRead] = []
    format: TestCaseFormatRead | None = None  # the project's test case format (or the industry standard)
    test_cases: list[TestCaseRead]


class TestCaseVersionRead(BaseModel):
    __test__ = False

    version: int
    status: PlanStatus
    provider: str
    created_at: datetime
    approved_at: datetime | None


class ImportSheetRead(BaseModel):
    """One sheet of the file: which feature it would go to and what it holds."""

    sheet: str
    rows: int
    columns: list[str]
    feature_id: int | None  # the feature of the same name, if there is one
    new_feature: str  # otherwise, the name a new feature would get
    include: bool  # suggested: it has rows and a title column
    samples: list[dict[str, str]]
    warnings: list[str]


class ImportColumnRead(BaseModel):
    name: str
    role: str  # guessed from the header (or the project's format); "skip" leaves it out


class ImportStatusRead(BaseModel):
    label: str  # as written in the file, e.g. "Pass"
    status: ExecutionStatus | None  # what it is saved as; None: unknown, saved as Not tested


class ImportPreviewRead(BaseModel):
    sheets: list[ImportSheetRead]
    columns: list[ImportColumnRead]
    statuses: list[ImportStatusRead]
    features: list[dict[str, int | str]]
    roles: list[str]


class ImportSheetResult(BaseModel):
    sheet: str
    feature_id: int
    imported: int
    skipped: int  # rows with no title (blank or section rows)


class ImportSummaryRead(BaseModel):
    imported: int
    skipped: int
    replaced: int  # earlier imported cases removed because their sheet was imported again with replace
    sheets: list[ImportSheetResult]
    warnings: list[str]


class ImportResultRead(BaseModel):
    summary: ImportSummaryRead
    test_cases: TestCaseSetRead


class ImportSheetPlan(BaseModel):
    sheet: str = Field(max_length=100)
    include: bool = True
    feature_id: int | None = Field(default=None, ge=1, le=2**63 - 1)  # an existing feature, or
    new_feature: str = Field(default="", max_length=80)  # the name of a new one
    replace: bool = False  # remove the feature's earlier imported (not linked) cases first


class ImportPlan(BaseModel):
    columns: dict[str, str] = Field(default_factory=dict, max_length=200)  # {column name: role}
    sheets: list[ImportSheetPlan] = Field(max_length=30)
