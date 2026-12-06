"""Features: named parts of a project (Login, Payment ...) that sources and requirements are grouped under.

Every project has at least one feature; a new project starts with "General". A file can cover several features
(one row per pair in file_features). Each requirement belongs to one feature, which the analysis assigns.
"""

from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from .project import utc_now

DEFAULT_FEATURE = "General"


class Feature(SQLModel, table=True):
    __tablename__ = "features"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    name: str = Field(max_length=80)
    position: int = 0  # display order within the project, smallest first
    # When a person approved this feature's requirements; cleared when any of them (or their answers) change.
    # The project counts as approved when every feature that has requirements is approved.
    requirements_approved_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)


class FileFeature(SQLModel, table=True):
    """One link from an uploaded file to a feature it covers."""

    __tablename__ = "file_features"

    file_id: int = Field(foreign_key="requirement_files.id", ondelete="CASCADE", primary_key=True)
    feature_id: int = Field(foreign_key="features.id", ondelete="CASCADE", primary_key=True, index=True)
