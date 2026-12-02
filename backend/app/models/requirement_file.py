"""Requirement file table: one row per uploaded document, with its extracted text."""

from datetime import datetime
from enum import Enum

from sqlmodel import Field, SQLModel

from .project import utc_now


class FileStatus(str, Enum):
    READY = "Ready"
    NO_TEXT = "No text found"
    FAILED = "Failed"


class RequirementFile(SQLModel, table=True):
    __tablename__ = "requirement_files"

    id: int | None = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE", index=True)
    filename: str = Field(max_length=255)
    file_type: str = Field(max_length=10)  # PDF, DOCX or TXT
    size_bytes: int
    stored_name: str  # the file's name on disk (unique, never the user's filename)
    extracted_text: str = ""
    status: FileStatus = FileStatus.READY
    created_at: datetime = Field(default_factory=utc_now)
