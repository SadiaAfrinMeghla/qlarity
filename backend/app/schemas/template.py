"""What the API takes and sends for templates."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

TemplateName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]


class TemplateCreate(BaseModel):
    kind: Literal["analysis"] = "analysis"
    name: TemplateName
    instructions: Instructions = ""


class TemplateUpdate(BaseModel):
    name: TemplateName | None = None
    instructions: Instructions | None = None


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    name: str
    instructions: str
    created_at: datetime
    updated_at: datetime
