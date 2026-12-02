"""What the analysis API accepts and returns."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AnalysisRequest(BaseModel):
    pasted_text: str = Field(default="", max_length=200_000)  # text typed or pasted in the browser


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    provider: str
    model: str
    created_at: datetime
    result: dict[str, Any]
