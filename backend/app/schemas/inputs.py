"""What the "what would this be built from?" check sends back."""

from typing import Literal

from pydantic import BaseModel

from .built_from import BuiltFromRead


class InputsRead(BaseModel):
    output: Literal["plan", "scenarios", "test-cases"]
    mode: Literal["flexible", "guided"]
    can_create: bool  # False: blocked (the reason is in `blocked`)
    blocked: str
    warnings: list[str]  # flexible mode: inputs not ready; send accept_warnings=true to go ahead anyway
    built_from: list[BuiltFromRead]  # what a new output would be made from; empty when blocked
