"""What the test scenario API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from ..models.scenario import Priority, ScenarioType
from ..models.test_plan import PlanStatus
from .built_from import BuiltFromRead

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Module = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class ScenarioIn(BaseModel):
    requirement_codes: list[Code] = Field(min_length=1)
    module: Module = "General"
    title: Title
    description: Text = ""
    type: ScenarioType = ScenarioType.POSITIVE
    priority: Priority = Priority.MEDIUM


class ScenarioUpdate(BaseModel):
    """Send only the fields that change."""

    requirement_codes: list[Code] | None = Field(default=None, min_length=1)
    module: Module | None = None
    title: Title | None = None
    description: Text | None = None
    type: ScenarioType | None = None
    priority: Priority | None = None


class LinkRead(BaseModel):
    code: str
    title: str  # the requirement's title when the link was made
    state: Literal["ok", "changed", "missing"]  # compared with today's requirements
    current_title: str


class ScenarioRead(BaseModel):
    code: str
    module: str
    title: str
    description: str
    type: ScenarioType
    priority: Priority
    requirements: list[LinkRead]
    feature_id: int | None  # the feature of the first requirement it covers


class ScenarioFeatureRead(BaseModel):
    """One feature's scenarios in this version: each feature is approved and reviewed on its own."""

    feature_id: int
    name: str
    scenarios: int
    status: Literal["Draft", "Approved", "Not started"]
    needs_review: bool
    review_reasons: list[str]


class ScenarioSetRead(BaseModel):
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
    uncovered: list[str]  # requirement codes with no scenario
    approved_features: list[int] = []
    features: list[ScenarioFeatureRead] = []
    scenarios: list[ScenarioRead]


class ScenarioVersionRead(BaseModel):
    version: int
    status: PlanStatus
    provider: str
    created_at: datetime
    approved_at: datetime | None
