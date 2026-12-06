"""What the requirements, questions and approval API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal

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
    quote: str
    origin: RequirementOrigin
    feature_id: int | None  # the feature it belongs to
    external_ref: str  # e.g. a Jira key; "" when there is none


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


class FeatureApprovalRead(BaseModel):
    """One feature's requirements: each feature can be approved on its own."""

    feature_id: int
    name: str
    approved: bool
    approved_at: datetime | None
    requirements: int
    open_questions: int  # this feature's open questions, plus any about the whole document
    can_approve: bool
    reason: str


class ApprovalRead(BaseModel):
    approved: bool  # every feature with requirements is approved
    approved_at: datetime | None
    requirements: int
    open_questions: int
    can_approve: bool
    reason: str  # why approving is blocked, or "" when it is allowed
    features: list[FeatureApprovalRead] = []


Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
ExternalRef = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
ReqType = Literal["Functional", "Non-functional"]
ReqStatus = Literal[
    "Confirmed", "Needs clarification", "Vague", "Assumption"
]  # Assumption: written down by a person, not yet confirmed


class RequirementCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    module: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = "General"
    description: Text = ""
    type: ReqType = "Functional"
    status: ReqStatus = "Needs clarification"
    source: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = "Manual entry"
    external_ref: ExternalRef = ""


class RequirementUpdate(BaseModel):
    """Send only the fields that change."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None = None
    module: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    description: Text | None = None
    type: ReqType | None = None
    status: ReqStatus | None = None
    source: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    external_ref: ExternalRef | None = None  # "" removes it
