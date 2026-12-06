"""Requirements and clarification questions: one row each, so they can be answered and approved one by one."""

from datetime import datetime
from enum import Enum

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now


class RequirementOrigin(str, Enum):
    AI = "AI"  # found by the Requirement Analysis Agent; replaced when the analysis runs again
    MANUAL = "Manual"  # added by a person; kept when the analysis runs again


class Requirement(SQLModel, table=True):
    __tablename__ = "requirements"
    __table_args__ = (UniqueConstraint("project_id", "code"),)

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    code: str = Field(max_length=20)  # REQ-001: the ID people see and trace test cases to
    module: str = "General"
    title: str
    description: str = ""
    type: str = "Functional"  # Functional or Non-functional
    status: str = "Needs clarification"  # Confirmed, Needs clarification or Vague
    source: str = ""
    quote: str = Field(default="", sa_column_kwargs={"server_default": ""})  # exact sentence it came from
    origin: RequirementOrigin = RequirementOrigin.AI
    # The feature it belongs to. Always set by the app; the database empties it only if the feature row goes.
    feature_id: int | None = Field(default=None, foreign_key="features.id", ondelete="SET NULL", index=True)
    # A reference outside Qlarity, such as a Jira key (SHOP-123). Typed by a person, never made up by the AI. It is
    # not part of what the requirement says, so changing it never resets approval or puts outputs in review.
    external_ref: str = Field(default="", max_length=100, sa_column_kwargs={"server_default": ""})
    created_at: datetime = Field(default_factory=utc_now)


class QuestionStatus(str, Enum):
    OPEN = "Open"
    ANSWERED = "Answered"


class Question(SQLModel, table=True):
    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("project_id", "code"),)

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    code: str = Field(max_length=20)  # Q-01
    requirement_code: str = "—"  # REQ-001, or "—" for the whole document
    question: str
    reason: str = ""
    suggested_answer: str = ""
    answer: str = ""
    status: QuestionStatus = QuestionStatus.OPEN
    answered_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)
