"""What the requirements, questions and approval API accepts and returns."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from ..models.requirement import QuestionStatus, RequirementOrigin


class RequirementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    module: str
    title: str
    description: str
    type: str
    status: str
    source: str
    origin: RequirementOrigin


class QuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    requirement_code: str
    question: str
    reason: str
    suggested_answer: str
    answer: str
    status: QuestionStatus
    answered_at: datetime | None


class AnswerIn(BaseModel):
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class ApprovalRead(BaseModel):
    approved: bool
    approved_at: datetime | None
    requirements: int
    open_questions: int
    can_approve: bool
    reason: str  # why approving is blocked, or "" when it is allowed
