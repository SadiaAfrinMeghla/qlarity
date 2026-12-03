"""409 answers for "not allowed right now", with the warnings a person can accept in flexible mode."""

from typing import Annotated

from fastapi import HTTPException, Query, status

from ..services.workflow import BlockedError


class BlockedHTTPError(HTTPException):
    def __init__(self, error: BlockedError):
        super().__init__(status.HTTP_409_CONFLICT, detail=str(error))
        self.warnings = error.warnings
        self.can_accept = error.can_accept


def conflict(error: Exception) -> HTTPException:
    """The 409 for a service error. A BlockedError also carries its warnings and whether they can be accepted."""
    if isinstance(error, BlockedError):
        return BlockedHTTPError(error)
    return HTTPException(status.HTTP_409_CONFLICT, detail=str(error))


# ?accept_warnings=true: go ahead although the inputs are not approved or out of date (flexible mode only)
AcceptWarnings = Annotated[bool, Query(description="Go ahead despite the warnings. Ignored in guided mode.")]
