"""How the project's workflow mode turns "this input is not ready" into a warning or a block.

Flexible (the default): the app tells you what is not approved or out of date, and goes on if you accept the
warnings. Guided: the same problems stop the work, as before. Problems that cannot be worked around, such as no
requirements at all, are never warnings: the services raise those directly.
"""

from ..models.project import Project


class BlockedError(Exception):
    """Work cannot go ahead. str(error) is safe to show to the user.

    warnings: the problems found (flexible mode only); can_accept: True when sending accept_warnings=true would let
    the work go ahead.
    """

    def __init__(self, message: str, warnings: list[str] | None = None, can_accept: bool = False):
        super().__init__(message)
        self.warnings = list(warnings or [])
        self.can_accept = can_accept


def enforce(project: Project, warnings: list[str], accept: bool, error: type[BlockedError]) -> None:
    """Raise `error` unless there is nothing to warn about, or the project is flexible and the person accepted."""
    if not warnings:
        return
    if project.workflow_mode == "guided":
        raise error(warnings[0])  # a lock: the first problem, and accepting makes no difference
    if not accept:
        raise error(" ".join(warnings), warnings=warnings, can_accept=True)
