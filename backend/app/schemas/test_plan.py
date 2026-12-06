"""What the QA test plan API accepts and returns."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from ..models.test_plan import PlanStatus
from .built_from import BuiltFromRead


class PlanGenerateIn(BaseModel):
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)] = ""


class SectionIn(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]


class PlanSection(BaseModel):
    key: str
    title: str
    body: str


class TestPlanRead(BaseModel):
    __test__ = False  # not a pytest test class

    id: int
    version: int
    status: PlanStatus
    sections: list[PlanSection]
    warnings: list[str]
    notes: str
    provider: str
    model: str
    created_at: datetime
    approved_at: datetime | None
    needs_review: bool  # a requirement changed, was removed or was added after this plan was made
    review_reasons: list[str]  # plain sentences naming them
    built_from: list[BuiltFromRead]


class PlanVersionRead(BaseModel):
    version: int
    status: PlanStatus
    provider: str
    created_at: datetime
    approved_at: datetime | None
