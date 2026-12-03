"""What the API sends back for uploaded files."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from ..models.requirement_file import FileStatus


class RequirementFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    filename: str
    file_type: str
    size_bytes: int
    status: FileStatus
    created_at: datetime
    feature_ids: list[int] = []  # the features the file covers


class RequirementFileText(BaseModel):
    id: int
    filename: str
    status: FileStatus
    text: str
