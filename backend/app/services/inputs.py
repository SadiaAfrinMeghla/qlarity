"""What a new plan, scenario set or test case set would be built from, and whether it can be made right now.

This only looks: it never calls the AI or saves anything. It uses the same checks as generating, so what it says
matches what generating would do.
"""

from sqlmodel import Session

from . import built_from
from . import scenarios as scenario_service
from . import test_cases as case_service
from . import test_plans as plan_service
from .projects import get_project

OUTPUTS = ("plan", "scenarios", "test-cases")


def suggest(session: Session, project_id: int, output: str) -> dict:
    """The suggested "built from" for a new output.

    can_create is False when something blocks it (blocked says what): no inputs at all, or guided mode and an input
    that is not ready. In flexible mode, warnings lists what is not ready; accepting them lets it go ahead.
    """
    project = get_project(session, project_id)
    if output == "plan":
        blocked, warnings, case_set = plan_service.check_inputs(session, project)
        sources = built_from.record(built_from.requirements(project), built_from.test_cases(case_set))
    elif output == "scenarios":
        blocked, warnings = scenario_service.check_inputs(session, project)
        sources = built_from.record(built_from.requirements(project))
    else:
        blocked, warnings, scenario_set = case_service.check_inputs(session, project)
        sources = case_service.built_from_inputs(session, project, scenario_set) if scenario_set else []

    if not blocked and warnings and project.workflow_mode == "guided":
        blocked, warnings = warnings[0], []  # a lock, worded like the 409 that generating would give
    if blocked:
        return {"output": output, "mode": project.workflow_mode, "can_create": False, "blocked": blocked,
                "warnings": [], "built_from": []}  # fmt: skip
    return {"output": output, "mode": project.workflow_mode, "can_create": True, "blocked": "",
            "warnings": warnings, "built_from": sources}  # fmt: skip
