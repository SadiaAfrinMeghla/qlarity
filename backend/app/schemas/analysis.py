"""What the analysis API accepts and returns."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AnalysisRequest(BaseModel):
    pasted_text: str = Field(default="", max_length=200_000)  # text typed or pasted in the browser
    feature_ids: list[int] = Field(default=[], max_length=200)  # only these features; empty: the whole project
    template_id: int | None = None  # an analysis template whose instructions go to the AI
    notes: str = Field(default="", max_length=4000)  # extra guidance for this run only


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    provider: str
    model: str
    created_at: datetime
    result: dict[str, Any]
    changes: dict[str, Any]
    feature_ids: list[int]  # empty: the whole project
    notes: str
    template_name: str
