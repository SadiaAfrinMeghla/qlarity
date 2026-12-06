"""The "built from" record as the API sends it."""

from typing import Literal

from pydantic import BaseModel


class BuiltFromRead(BaseModel):
    """One input an output was made from."""

    type: Literal["requirements", "plan", "scenarios", "test_cases"]
    id: int | None  # none for the requirements, which are not versioned yet
    version: int | None
    approved: bool  # whether that input was approved when the output was made
