"""The "built from" record: what an output was made from.

Each entry is {"type", "id", "version", "approved"}: "requirements" (no id or version yet), "plan", "scenarios" or
"test_cases".
It is saved when an output is made and never changed by later edits, so the app can always say what a plan,
scenario set or test case set was built on, and whether that input was approved at the time.
"""

from typing import Any

from ..models.project import Project
from ..models.scenario import ScenarioSet
from ..models.test_case import TestCaseSet
from ..models.test_plan import PlanStatus, TestPlan


def requirements(project: Project, approved: bool | None = None) -> dict[str, Any]:
    """`approved` overrides the project's approval, e.g. with one feature's when only that feature was used."""
    return {
        "type": "requirements",
        "id": None,
        "version": None,
        "approved": project.requirements_approved_at is not None if approved is None else approved,
    }


def plan(item: TestPlan | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {"type": "plan", "id": item.id, "version": item.version, "approved": item.status == PlanStatus.APPROVED}


def scenarios(item: ScenarioSet | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {"type": "scenarios", "id": item.id, "version": item.version, "approved": item.status == PlanStatus.APPROVED}


def test_cases(item: TestCaseSet | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {"type": "test_cases", "id": item.id, "version": item.version,
            "approved": item.status == PlanStatus.APPROVED}  # fmt: skip


def record(*entries: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The entries that exist, in the order given."""
    return [e for e in entries if e is not None]
