"""What the API takes and sends for features."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

# Surrounding spaces are removed before the length check, so "  " is rejected.
FeatureName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class FeatureCreate(BaseModel):
    name: FeatureName


class FeatureUpdate(BaseModel):
    name: FeatureName


class FeatureOrder(BaseModel):
    ids: list[int]  # every feature id of the project, in the order they should be shown


class FileFeatureIds(BaseModel):
    feature_ids: list[int]


class FeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    position: int
    file_count: int = 0
    requirement_count: int = 0
