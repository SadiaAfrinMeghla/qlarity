"""Analysis table: one row per Requirement Analysis run. The newest row is the current analysis."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON
from sqlmodel import Field, SQLModel

from .project import utc_now


class Analysis(SQLModel, table=True):
    __tablename__ = "analyses"

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    result: dict[str, Any] = Field(sa_type=JSON)  # the agent's output: requirements, findings, questions
    provider: str = ""  # which AI made it, e.g. "gemini"
    model: str = ""  # which model, e.g. "gemini-3.5-flash-lite"
    created_at: datetime = Field(default_factory=utc_now)
