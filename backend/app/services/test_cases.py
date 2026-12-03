"""Test cases: generate with the agent, read with link checks, edit, record results, approve.

The design of a case (title, steps, expected result ...) is versioned like scenarios: an approved set is never
changed, and an edit saves a new draft. A tester's result is not part of the design, so it is recorded on the
current set in place, whatever its status, and copied into any new version.
"""

from typing import Any

from sqlmodel import Session, func, select

from ..agents import test_cases as agent
from ..ai.base import AIProvider
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.scenario import Priority, ScenarioSet
from ..models.test_case import Automation, ExecutionStatus, TestCase, TestCaseSet
from ..models.test_plan import PlanStatus, TestPlan
from . import built_from, workflow
from . import scenarios as scenario_service
from .projects import get_project

DESIGN_FIELDS = ("title", "preconditions", "test_data", "steps", "expected_result", "priority", "automation")
RESULT_FIELDS = ("actual_result", "execution_status", "bug_ticket", "comment", "executed_at")


class TestCaseSetNotFoundError(Exception):
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class


class TestCaseNotFoundError(Exception):
    __test__ = False


NO_SCENARIOS = "There are no test scenarios yet. Generate the test scenarios first."


class TestCaseBlockedError(workflow.BlockedError):
    """Not allowed right now. str(error) is safe to show to the user."""

    __test__ = False


class TestCaseInvalidError(Exception):
    """The request names something that does not exist. str(error) is safe to show to the user."""

    __test__ = False


# ---- reading ----


def latest_set(session: Session, project_id: int) -> TestCaseSet:
    get_project(session, project_id)
    query = select(TestCaseSet).where(TestCaseSet.project_id == project_id).order_by(TestCaseSet.version.desc())
    case_set = session.exec(query.limit(1)).first()
    if case_set is None:
        raise TestCaseSetNotFoundError(project_id)
    return case_set


def versions(session: Session, project_id: int) -> list[TestCaseSet]:
    get_project(session, project_id)
    query = select(TestCaseSet).where(TestCaseSet.project_id == project_id).order_by(TestCaseSet.version.desc())
    return list(session.exec(query).all())


def describe(session: Session, case_set: TestCaseSet) -> dict[str, Any]:
    """The set with its cases, each scenario link checked against today's scenarios, and why it needs review."""
    current_set = _latest_scenario_set(session, case_set.project_id)
    current = _scenario_snapshots(session, current_set)
    cases = []
    for case in _cases(session, case_set.id):
        now = current.get(case.scenario_code)
        snapshot = {"title": case.scenario_title, "requirement_codes": case.requirement_codes}
        state = "missing" if now is None else "ok" if now == snapshot else "changed"
        link = {"code": case.scenario_code, **snapshot, "state": state,
                "current_title": now["title"] if now else "",
                "current_requirement_codes": now["requirement_codes"] if now else []}  # fmt: skip
        cases.append({**case.model_dump(exclude={"id", "set_id", "scenario_code", "scenario_title"}), "scenario": link})

    covered = {case["scenario"]["code"] for case in cases}
    reasons = _review_reasons(case_set, current_set, cases)
    counts = {status.value: 0 for status in ExecutionStatus}
    for case in cases:
        counts[case["execution_status"].value] += 1
    return {
        **case_set.model_dump(),
        "needs_review": bool(reasons),
        "review_reasons": reasons,
        "uncovered": [code for code in current if code not in covered],
        "results": counts,
        "test_cases": cases,
    }


# ---- generating ----


def check_ready(session: Session, project_id: int, accept_warnings: bool = False) -> ScenarioSet:
    """The scenarios to build on, or the reason there are none. Cheap: call it before loading the AI."""
    return _scenarios_to_build_on(session, get_project(session, project_id), accept_warnings)


def generate(session: Session, project_id: int, provider: AIProvider, accept_warnings: bool = False) -> TestCaseSet:
    """Draft a new set from the scenarios. Nothing is saved if any AI request fails.

    Unapproved or out-of-date scenarios are a warning (a block in guided mode); no scenarios at all is a block.
    """
    project = get_project(session, project_id)
    scenario_set = check_ready(session, project_id, accept_warnings)
    details = scenario_service.describe(session, scenario_set)
    plan = session.get(TestPlan, scenario_set.plan_id) if scenario_set.plan_id else None
    data = agent.TestCaseInput(
        project_name=project.name,
        scenarios=[
            {
                **{k: s[k] for k in ("code", "module", "title", "description")},
                "type": s["type"].value,
                "priority": s["priority"].value,
                "requirement_codes": [link["code"] for link in s["requirements"]],
            }
            for s in details["scenarios"]
        ],  # fmt: skip
        requirements=[
            {"code": r.code, "title": r.title, "description": r.description} for r in _requirements(session, project_id)
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer}
            for q in _answered(session, project_id)
        ],
        plan_sections=[s for s in plan.sections if s["key"] in agent.PLAN_SECTIONS_USED] if plan else [],
    )
    result = agent.generate(provider, data)  # slow: one AI request per batch of scenarios

    case_set = TestCaseSet(
        project_id=project_id,
        version=_next_version(session, project_id),
        warnings=result["warnings"],
        provider=provider.name,
        model=getattr(provider, "model", ""),
        scenario_set_id=scenario_set.id,
        built_from=built_from_inputs(session, project, scenario_set),
    )
    session.add(case_set)
    session.flush()  # gives the set its id, inside the same transaction
    for item in result["test_cases"]:
        session.add(TestCase(set_id=case_set.id, **_design(item), code=item["code"],
                             scenario_code=item["scenario_code"], scenario_title=item["scenario_title"],
                             requirement_codes=item["requirement_codes"]))  # fmt: skip
    session.commit()
    session.refresh(case_set)
    return case_set


# ---- editing the design ----


def add_case(session: Session, project_id: int, fields: dict[str, Any]) -> TestCaseSet:
    snapshot = _known_scenario(session, project_id, fields["scenario_code"])
    case_set = _editable_set(session, project_id)
    taken = [c.code for c in _cases(session, case_set.id)]
    code = f"TC-{max((int(c.split('-')[1]) for c in taken), default=0) + 1:03d}"
    session.add(TestCase(set_id=case_set.id, code=code, **snapshot, **_design(fields)))
    session.commit()
    return case_set


def update_case(session: Session, project_id: int, code: str, changes: dict[str, Any]) -> TestCaseSet:
    """Change a case's design. Saving its scenario_code refreshes the snapshot, which is how a link is reviewed."""
    snapshot = _known_scenario(session, project_id, changes["scenario_code"]) if "scenario_code" in changes else None
    _find_case(session, latest_set(session, project_id), code)  # 404 before anything is copied
    case_set = _editable_set(session, project_id)
    case = _find_case(session, case_set, code)
    for field in DESIGN_FIELDS:
        if field in changes:
            setattr(case, field, changes[field])
    for field, value in (snapshot or {}).items():
        setattr(case, field, value)
    session.add(case)
    session.commit()
    return case_set


def delete_case(session: Session, project_id: int, code: str) -> TestCaseSet:
    _find_case(session, latest_set(session, project_id), code)
    case_set = _editable_set(session, project_id)
    session.delete(_find_case(session, case_set, code))
    session.commit()
    return case_set


# ---- recording results ----


def record_result(session: Session, project_id: int, code: str, result: dict[str, Any]) -> TestCaseSet:
    """Save a tester's result on the current set, in place: no new version, and the approval stays."""
    case_set = latest_set(session, project_id)
    case = _find_case(session, case_set, code)
    case.execution_status = ExecutionStatus(result["status"])
    case.actual_result = result.get("actual_result", "")
    case.bug_ticket = result.get("bug_ticket", "")
    case.comment = result.get("comment", "")
    case.executed_at = None if case.execution_status == ExecutionStatus.NOT_TESTED else utc_now()
    session.add(case)
    session.commit()
    return case_set


# ---- review and approval ----


def mark_reviewed(session: Session, project_id: int, accept_warnings: bool = False) -> TestCaseSet:
    """A person confirms the cases still hold after the scenarios changed.

    Allowed only when every link matches today's scenarios (re-save a changed link to review it). The set then moves
    onto the current approved scenarios. An approved set is kept; the result is a new draft.
    """
    project = get_project(session, project_id)
    scenario_set = _scenarios_to_build_on(session, project, accept_warnings)
    details = describe(session, latest_set(session, project_id))
    if not details["needs_review"]:
        raise TestCaseBlockedError("Nothing to review: these test cases already match the current scenarios.")
    unresolved = sorted({c["scenario"]["code"] for c in details["test_cases"] if c["scenario"]["state"] != "ok"})
    if unresolved:
        raise TestCaseBlockedError(
            f"Review the links to {', '.join(unresolved)} first: edit each test case that tests them and save it."
        )
    case_set = _editable_set(session, project_id)
    case_set.scenario_set_id = scenario_set.id
    case_set.built_from = built_from_inputs(session, project, scenario_set)
    session.add(case_set)
    session.commit()
    session.refresh(case_set)
    return case_set


def approve(session: Session, project_id: int, accept_warnings: bool = False) -> TestCaseSet:
    project = get_project(session, project_id)
    case_set = latest_set(session, project_id)
    if case_set.status == PlanStatus.APPROVED:
        raise TestCaseBlockedError(f"Test cases v{case_set.version} are already approved.")
    _scenarios_to_build_on(session, project, accept_warnings)
    details = describe(session, case_set)
    if details["needs_review"]:
        raise TestCaseBlockedError("These test cases need review: " + " ".join(details["review_reasons"]))
    if not details["test_cases"]:
        raise TestCaseBlockedError("There are no test cases to approve.")
    case_set.status = PlanStatus.APPROVED
    case_set.approved_at = utc_now()
    session.add(case_set)
    session.commit()
    session.refresh(case_set)
    return case_set


# ---- helpers ----


def check_inputs(session: Session, project: Project) -> tuple[str | None, list[str], ScenarioSet | None]:
    """(a reason test cases can never be made now, or None; warnings a person may accept; the scenarios to use).

    Scenarios that are not approved, or that need review, are warnings. Having no scenarios is a block.
    """
    scenario_set = _latest_scenario_set(session, project.id)
    if scenario_set is None:
        return NO_SCENARIOS, [], None
    warnings = []
    if scenario_set.status != PlanStatus.APPROVED:
        warnings.append("Approve the test scenarios first. Test cases are built on the approved scenarios.")
    elif scenario_service.describe(session, scenario_set)["needs_review"]:
        warnings.append("The test scenarios need review because the plan or requirements changed. Update them first.")
    return None, warnings, scenario_set


def _scenarios_to_build_on(session: Session, project: Project, accept_warnings: bool) -> ScenarioSet:
    """The newest scenario set, after checking it is ready. Warnings are accepted in flexible mode, locks in guided."""
    blocked, warnings, scenario_set = check_inputs(session, project)
    if blocked:
        raise TestCaseBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, TestCaseBlockedError)
    return scenario_set


def built_from_inputs(session: Session, project: Project, scenario_set: ScenarioSet) -> list[dict[str, Any]]:
    """The inputs the cases are made from: the scenarios, the plan they were built on, and the requirements."""
    plan = session.get(TestPlan, scenario_set.plan_id) if scenario_set.plan_id else None
    return built_from.record(
        built_from.scenarios(scenario_set), built_from.plan(plan), built_from.requirements(project)
    )


def _review_reasons(case_set: TestCaseSet, current_set: ScenarioSet | None, cases: list) -> list[str]:
    reasons = []
    if current_set is None or current_set.id != case_set.scenario_set_id:
        reasons.append("The test scenarios changed after these test cases were made.")
    for case in cases:
        link = case["scenario"]
        if link["state"] == "missing":
            reasons.append(f"{case['code']} tests {link['code']}, which no longer exists.")
        elif link["state"] == "changed":
            reasons.append(f"{case['code']} tests {link['code']}, which changed: {_what_changed(link)}.")
    return reasons


def _what_changed(link: dict[str, Any]) -> str:
    changes = []
    if link["title"] != link["current_title"]:
        changes.append(f'title "{link["title"]}" is now "{link["current_title"]}"')
    if link["requirement_codes"] != link["current_requirement_codes"]:
        before, after = ", ".join(link["requirement_codes"]), ", ".join(link["current_requirement_codes"])
        changes.append(f"requirements {before or 'none'} are now {after or 'none'}")
    return " and ".join(changes)


def _editable_set(session: Session, project_id: int) -> TestCaseSet:
    """The current set if it is a draft; otherwise a new draft copy (results included), so an approved set is kept."""
    current = latest_set(session, project_id)
    if current.status == PlanStatus.DRAFT:
        return current
    copy = TestCaseSet(
        project_id=project_id,
        version=current.version + 1,
        warnings=[],
        provider="manual",
        scenario_set_id=current.scenario_set_id,
        built_from=current.built_from,
    )
    session.add(copy)
    session.flush()
    for case in _cases(session, current.id):
        session.add(TestCase(**case.model_dump(exclude={"id", "set_id"}), set_id=copy.id))
    session.flush()
    return copy


def _design(fields: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": fields["title"],
        "preconditions": fields.get("preconditions", ""),
        "test_data": fields.get("test_data", ""),
        "steps": fields.get("steps", ""),
        "expected_result": fields.get("expected_result", ""),
        "priority": Priority(fields.get("priority", Priority.MEDIUM)),
        "automation": Automation(fields.get("automation", Automation.NO)),
    }


def _known_scenario(session: Session, project_id: int, code: str) -> dict[str, Any]:
    """Today's snapshot of one scenario, ready to store on a case. An unknown code is refused."""
    get_project(session, project_id)
    wanted = code.strip().upper()
    snapshot = _scenario_snapshots(session, _latest_scenario_set(session, project_id)).get(wanted)
    if snapshot is None:
        raise TestCaseInvalidError(f"Unknown scenario: {wanted}.")
    return {"scenario_code": wanted, "scenario_title": snapshot["title"],
            "requirement_codes": snapshot["requirement_codes"]}  # fmt: skip


def _scenario_snapshots(session: Session, scenario_set: ScenarioSet | None) -> dict[str, dict[str, Any]]:
    """{"TS-001": {"title": ..., "requirement_codes": [...]}} for every scenario in the set, in code order."""
    if scenario_set is None:
        return {}
    details = scenario_service.describe(session, scenario_set)
    return {s["code"]: {"title": s["title"], "requirement_codes": [link["code"] for link in s["requirements"]]}
            for s in details["scenarios"]}  # fmt: skip


def _latest_scenario_set(session: Session, project_id: int) -> ScenarioSet | None:
    try:
        return scenario_service.latest_set(session, project_id)
    except scenario_service.ScenarioSetNotFoundError:
        return None


def _find_case(session: Session, case_set: TestCaseSet, code: str) -> TestCase:
    query = select(TestCase).where(TestCase.set_id == case_set.id, TestCase.code == code.strip().upper())
    case = session.exec(query).first()
    if case is None:
        raise TestCaseNotFoundError(code)
    return case


def _cases(session: Session, set_id: int) -> list[TestCase]:
    """In number order: TC-999 before TC-1000 (plain text order would put TC-1000 first)."""
    query = select(TestCase).where(TestCase.set_id == set_id)
    return list(session.exec(query.order_by(func.length(TestCase.code), TestCase.code)).all())


def _requirements(session: Session, project_id: int) -> list[Requirement]:
    query = select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.code)
    return list(session.exec(query).all())


def _answered(session: Session, project_id: int) -> list[Question]:
    query = select(Question).where(Question.project_id == project_id, Question.status == QuestionStatus.ANSWERED)
    return list(session.exec(query.order_by(Question.code)).all())


def _next_version(session: Session, project_id: int) -> int:
    highest = session.exec(select(func.max(TestCaseSet.version)).where(TestCaseSet.project_id == project_id)).one()
    return (highest or 0) + 1
