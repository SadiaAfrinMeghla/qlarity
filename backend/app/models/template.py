"""Templates: reusable guidance the QA team writes once and picks when it creates an output.

A template belongs to the workspace, not to one project, so every project can use it. For now the only kind is
"analysis": extra instructions for the Requirement Analysis Agent (what to focus on, terms to use). Later kinds
(plan, scenarios, test cases) use the same table.
"""

from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now

KINDS = ("analysis",)


class Template(SQLModel, table=True):
    __tablename__ = "templates"
    __table_args__ = (UniqueConstraint("kind", "name"),)

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(max_length=20, index=True)  # one of KINDS
    name: str = Field(max_length=80)
    instructions: str = ""  # the guidance given to the AI
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
