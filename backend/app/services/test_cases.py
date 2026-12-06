"""Test cases: generate with the agent, read with link checks, edit, record results, approve.

The design of a case (title, steps, expected result ...) is versioned like scenarios: an approved set is never
changed, and an edit saves a new draft. A tester's result is not part of the design, so it is recorded on the
current set in place, whatever its status, and copied into any new version.
"""

import hashlib
import json
from typing import Any

from sqlmodel import Session, func, select

from ..agents import test_cases as agent
from ..ai.base import AIProvider
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.scenario import Priority, ScenarioSet
from ..models.test_case import Automation, ExecutionStatus, TestCase, TestCaseSet
from ..models.test_plan import PlanStatus, TestPlan
from . import built_from, features, workflow
from . import scenarios as scenario_service
from . import test_case_formats as formats
from .projects import get_project

DESIGN_FIELDS = ("title", "preconditions", "test_data", "steps", "expected_result", "priority", "automation")
MAX_FIELDS = 30  # extra column values per case (the format's own columns, e.g. "Module / Pages")
RESULT_FIELDS = ("actual_result", "execution_status", "bug_ticket", "comment", "executed_at")


class TestCaseSetNotFoundError(Exception):
    __test__ = False  # its name starts with "Test", so tell pytest it is not a test class


class TestCaseNotFoundError(Exception):
    __test__ = False


NO_SCENARIOS = "There are no test scenarios yet. Generate the test scenarios first."
NO_FEATURE_SCENARIOS = "This feature has no test scenarios yet. Generate its scenarios first."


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
    feature_of = _case_features(session, case_set.project_id, current)
    cases = []
    for case in _cases(session, case_set.id):
        now = current.get(case.scenario_code)
        snapshot = {"title": case.scenario_title, "requirement_codes": case.requirement_codes}
        state = (
            "none" if not case.scenario_code  # imported, not linked yet: nothing to compare
            else "missing" if now is None else "ok" if now == snapshot else "changed"
        )  # fmt: skip
        link = {"code": case.scenario_code, **snapshot, "state": state,
                "current_title": now["title"] if now else "",
                "current_requirement_codes": now["requirement_codes"] if now else []}  # fmt: skip
        cases.append({**case.model_dump(exclude={"id", "set_id", "scenario_code", "scenario_title"}), "scenario": link,
                      "feature_id": feature_of(case)})  # fmt: skip
    fmt = formats.for_project(session, get_project(session, case_set.project_id))
    for case, shown in zip(cases, formats.display_ids(fmt, cases), strict=True):
        case["display_id"] = shown  # the ID in the team's format, e.g. TC-001 again in each feature's sheet

    covered = {case["scenario"]["code"] for case in cases if case["scenario"]["code"]}
    scenarios = _current_scenarios(session, current_set)
    tagged = _review_reasons(session, case_set, current_set, cases, scenarios)
    counts = {status.value: 0 for status in ExecutionStatus}
    for case in cases:
        counts[case["execution_status"].value] += 1
    return {
        **case_set.model_dump(),
        "needs_review": bool(tagged),
        "review_reasons": [reason for _, reason in tagged],
        "uncovered": [code for code in current if code not in covered],
        "results": counts,
        "features": _feature_rows(session, case_set, cases, scenarios, tagged),
        "format": {**fmt, "status_map": formats.status_map(fmt)},
        "test_cases": cases,
    }


# ---- generating ----


def check_ready(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> ScenarioSet:
    """The scenarios to build on, or the reason there are none. Cheap: call it before loading the AI."""
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])  # raises FeatureNotFoundError
    return _scenarios_to_build_on(session, get_project(session, project_id), accept_warnings, feature_id)


def generate(
    session: Session,
    project_id: int,
    provider: AIProvider,
    accept_warnings: bool = False,
    feature_id: int | None = None,
) -> TestCaseSet:
    """Draft a new set from the scenarios. Nothing is saved if any AI request fails.

    Unapproved or out-of-date scenarios are a warning (a block in guided mode); no scenarios at all is a block.
    With `feature_id`, only that feature's scenarios go to the AI: its old test cases are replaced, every other
    feature's test cases are copied unchanged with their results, and the new cases get codes after the highest
    the project has used, so no code is ever reused. Imported test cases that are not linked to a scenario are the
    team's own work: they are always kept, results included.
    """
    project = get_project(session, project_id)
    scenario_set = check_ready(session, project_id, accept_warnings, feature_id)
    details = scenario_service.describe(session, scenario_set)
    chosen = [s for s in details["scenarios"] if feature_id is None or s["feature_id"] == feature_id]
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
            for s in chosen
        ],  # fmt: skip
        requirements=[
            {"code": r.code, "title": r.title, "description": r.description} for r in _requirements(session, project_id)
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer}
            for q in _answered(session, project_id)
        ],
        plan_sections=[s for s in plan.sections if s["key"] in agent.PLAN_SECTIONS_USED] if plan else [],
        format=_own_format(session, project),
    )
    result = agent.generate(provider, data)  # slow: one AI request per batch of scenarios

    previous = _latest_or_none(session, project_id)
    kept = []  # copied unchanged: imported cases, and with feature_id every other feature's cases
    if previous is not None:
        feature_of = _case_features(session, project_id, _scenario_snapshots(session, scenario_set))
        kept = [c for c in _cases(session, previous.id)
                if not c.scenario_code or (feature_id is not None and feature_of(c) != feature_id)]  # fmt: skip
    first = _highest_code(session, project_id) if feature_id is not None or kept else 0
    now = _prints(chosen)
    if previous is not None and feature_id is not None:  # the other features keep their baseline, so changes show
        now = {**{c: v for c, v in _saved_prints(session, previous).items() if v[0] != feature_id}, **now}
    case_set = TestCaseSet(
        project_id=project_id,
        version=_next_version(session, project_id),
        warnings=result["warnings"],
        provider=provider.name,
        model=getattr(provider, "model", ""),
        scenario_set_id=scenario_set.id,
        built_from=built_from_inputs(session, project, scenario_set),
        scenario_prints=now,
        approved_features=(
            [f for f in previous.approved_features if f != feature_id] if previous and feature_id is not None else []
        ),
    )
    session.add(case_set)
    session.flush()  # gives the set its id, inside the same transaction
    for case in kept:  # exactly as they were, results included
        session.add(TestCase(**case.model_dump(exclude={"id", "set_id"}), set_id=case_set.id))
    for number, item in enumerate(result["test_cases"], start=first + 1):
        code = f"TC-{number:03d}" if first else item["code"]
        session.add(TestCase(set_id=case_set.id, **_design(item), code=code,
                             scenario_code=item["scenario_code"], scenario_title=item["scenario_title"],
                             requirement_codes=item["requirement_codes"]))  # fmt: skip
    _sync_status(session, case_set)
    session.commit()
    session.refresh(case_set)
    return case_set


# ---- editing the design ----


def add_case(session: Session, project_id: int, fields: dict[str, Any]) -> TestCaseSet:
    snapshot = _known_scenario(session, project_id, fields["scenario_code"])
    case_set = _editable_set(session, project_id, {_scenario_feature(session, project_id, snapshot["scenario_code"])})
    taken = [c.code for c in _cases(session, case_set.id)]
    code = f"TC-{max((int(c.split('-')[1]) for c in taken), default=0) + 1:03d}"
    session.add(TestCase(set_id=case_set.id, code=code, **snapshot, **_design(fields)))
    session.commit()
    return case_set


def update_case(session: Session, project_id: int, code: str, changes: dict[str, Any]) -> TestCaseSet:
    """Change a case's design. Saving its scenario_code refreshes the snapshot, which is how a link is reviewed."""
    snapshot = _known_scenario(session, project_id, changes["scenario_code"]) if "scenario_code" in changes else None
    old = _find_case(session, latest_set(session, project_id), code)  # 404 before anything is copied
    touched = {_feature_of(session, project_id, old)}
    if snapshot is not None:
        touched.add(_scenario_feature(session, project_id, snapshot["scenario_code"]))
    case_set = _editable_set(session, project_id, touched)
    case = _find_case(session, case_set, code)
    for field in DESIGN_FIELDS:
        if field in changes:
            setattr(case, field, changes[field])
    if changes.get("fields") is not None:  # only the columns sent change; an empty value removes one
        case.fields = clean_fields({**case.fields, **changes["fields"]})
    for field, value in (snapshot or {}).items():
        setattr(case, field, value)
    session.add(case)
    session.commit()
    return case_set


def delete_case(session: Session, project_id: int, code: str) -> TestCaseSet:
    old = _find_case(session, latest_set(session, project_id), code)
    touched = {_feature_of(session, project_id, old)}
    case_set = _editable_set(session, project_id, touched)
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
    if result.get("fields"):  # the tester's own extra columns, e.g. "Tested By"
        case.fields = clean_fields({**case.fields, **result["fields"]})
    session.add(case)
    session.commit()
    return case_set


# ---- review and approval ----


def mark_reviewed(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> TestCaseSet:
    """A person confirms the cases (all, or one feature's) still hold after the scenarios changed.

    Allowed only when every link matches today's scenarios (re-save a changed link to review it). The cases then
    move onto the current scenarios. An approved version is kept; the result is a new draft.
    """
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])
    scenario_set = _scenarios_to_build_on(session, project, accept_warnings, feature_id)
    details = describe(session, latest_set(session, project_id))
    row = _row(details, feature_id)
    if not row["needs_review"]:
        raise TestCaseBlockedError("Nothing to review: these test cases already match the current scenarios.")
    mine = [c for c in details["test_cases"] if feature_id in (None, c["feature_id"])]
    unresolved = sorted({c["scenario"]["code"] for c in mine if c["scenario"]["state"] in ("changed", "missing")})
    if unresolved:
        raise TestCaseBlockedError(
            f"Review the links to {', '.join(unresolved)} first: edit each test case that tests them and save it."
        )
    touched = {f["feature_id"] for f in details["features"]} if feature_id is None else {feature_id}
    scenarios = _current_scenarios(session, scenario_set)
    case_set = _editable_set(session, project_id, touched)
    saved = _saved_prints(session, case_set)
    case_set.scenario_prints = (
        _prints(scenarios) if feature_id is None
        else {**{c: v for c, v in saved.items() if v[0] != feature_id},
              **_prints([s for s in scenarios if s["feature_id"] == feature_id])}
    )  # fmt: skip
    case_set.scenario_set_id = scenario_set.id
    case_set.built_from = built_from_inputs(session, project, scenario_set)
    session.add(case_set)
    session.commit()
    session.refresh(case_set)
    return case_set


def approve(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> TestCaseSet:
    """Approve every feature's test cases, or only one feature's (`feature_id`)."""
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])
    case_set = latest_set(session, project_id)
    details = describe(session, case_set)
    row = _row(details, feature_id)
    if row["status"] == PlanStatus.APPROVED.value:
        raise TestCaseBlockedError(
            f"Test cases v{case_set.version} are already approved."
            if feature_id is None
            else "This feature's test cases are already approved."
        )
    mine = [c for c in details["test_cases"] if feature_id in (None, c["feature_id"])]
    if any(c["scenario"]["code"] for c in mine):  # imported cases not linked yet need no scenarios
        _scenarios_to_build_on(session, project, accept_warnings, feature_id)
    if row["needs_review"]:
        raise TestCaseBlockedError("These test cases need review: " + " ".join(row["review_reasons"]))
    if not row["test_cases"]:
        which = "There are no test cases" if feature_id is None else "This feature has no test cases"
        raise TestCaseBlockedError(f"{which} to approve.")
    chosen = {f["feature_id"] for f in details["features"] if f["test_cases"]} if feature_id is None else {feature_id}
    case_set.approved_features = sorted(set(case_set.approved_features) | chosen)
    _sync_status(session, case_set)
    session.commit()
    session.refresh(case_set)
    return case_set


# ---- helpers ----


def _case_features(session: Session, project_id: int, scenarios: dict[str, dict[str, Any]]):
    """A function giving a case's feature: its scenario's feature (the scenario's first requirement's feature).

    If the scenario is gone, the case's own first requirement code decides. An imported case not linked yet keeps
    its own feature.
    """
    feature_of = {r.code: r.feature_id for r in _requirements(session, project_id)}

    def feature(case: TestCase) -> int | None:
        if not case.scenario_code:
            return case.feature_id
        codes = scenarios[case.scenario_code]["requirement_codes"] if case.scenario_code in scenarios else []
        codes = codes or case.requirement_codes
        found = feature_of.get(codes[0]) if codes else None
        return found if found is not None else case.feature_id

    return feature


def _latest_or_none(session: Session, project_id: int) -> TestCaseSet | None:
    try:
        return latest_set(session, project_id)
    except TestCaseSetNotFoundError:
        return None


def _highest_code(session: Session, project_id: int) -> int:
    """The highest TC number the project has ever used, in any version."""
    query = select(TestCase.code).join(TestCaseSet, TestCase.set_id == TestCaseSet.id)
    codes = session.exec(query.where(TestCaseSet.project_id == project_id)).all()
    return max((int(c.split("-")[1]) for c in codes if c.split("-")[-1].isdigit()), default=0)


def check_inputs(
    session: Session, project: Project, feature_id: int | None = None
) -> tuple[str | None, list[str], ScenarioSet | None]:
    """(a reason test cases can never be made now, or None; warnings a person may accept; the scenarios to use).

    Scenarios that are not approved, or that need review, are warnings. Having no scenarios is a block. With
    `feature_id`, only that feature's scenarios count.
    """
    scenario_set = _latest_scenario_set(session, project.id)
    if scenario_set is None:
        return NO_SCENARIOS, [], None
    details = scenario_service.describe(session, scenario_set)
    if feature_id is None:
        status, review = details["status"].value, details["needs_review"]
    else:
        row = next((f for f in details["features"] if f["feature_id"] == feature_id and f["scenarios"]), None)
        if row is None:
            return NO_FEATURE_SCENARIOS, [], None
        status, review = row["status"], row["needs_review"]
    warnings = []
    if status != PlanStatus.APPROVED.value:
        warnings.append("Approve the test scenarios first. Test cases are built on the approved scenarios.")
    elif review:
        warnings.append("The test scenarios need review because the requirements changed. Update them first.")
    return None, warnings, scenario_set


def _scenarios_to_build_on(
    session: Session, project: Project, accept_warnings: bool, feature_id: int | None = None
) -> ScenarioSet:
    """The newest scenario set, after checking it is ready. Warnings are accepted in flexible mode, locks in guided."""
    blocked, warnings, scenario_set = check_inputs(session, project, feature_id)
    if blocked:
        raise TestCaseBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, TestCaseBlockedError)
    return scenario_set


def built_from_inputs(session: Session, project: Project, scenario_set: ScenarioSet) -> list[dict[str, Any]]:
    """The inputs the cases are made from: the scenarios and the requirements (and an old set's plan, if any)."""
    plan = session.get(TestPlan, scenario_set.plan_id) if scenario_set.plan_id else None
    return built_from.record(
        built_from.scenarios(scenario_set), built_from.plan(plan), built_from.requirements(project)
    )


def _review_reasons(
    session: Session, case_set: TestCaseSet, current_set: ScenarioSet | None, cases: list, scenarios: list
) -> list[tuple[int | None, str]]:
    """(feature id, sentence) for each reason the cases need review, so each feature sees only its own.

    Each feature's cases are compared with that feature's scenarios as they were when its cases were made. A
    feature whose cases were only imported was never built on scenarios, so its scenarios are not compared.
    """
    reasons: list[tuple[int | None, str]] = []
    linked = set()
    for case in cases:
        link = case["scenario"]
        if link["state"] == "missing":
            reasons.append((case["feature_id"], f"{case['code']} tests {link['code']}, which no longer exists."))
            linked.add(link["code"])
        elif link["state"] == "changed":
            reasons.append((case["feature_id"],
                            f"{case['code']} tests {link['code']}, which changed: {_what_changed(link)}."))  # fmt: skip
            linked.add(link["code"])
    saved = _saved_prints(session, case_set)
    if not saved:  # an old set with no record of its scenarios (or one with only imported cases)
        built = case_set.scenario_set_id is not None or any(c["scenario"]["code"] for c in cases)
        if built and (current_set is None or current_set.id != case_set.scenario_set_id):
            reasons.insert(0, (None, "The test scenarios changed after these test cases were made."))
        return reasons
    now = _prints(scenarios)
    subject = "these test cases were made"
    built_on = {feature_id for feature_id, _ in saved.values()} | {
        c["feature_id"] for c in cases if c["scenario"]["code"]
    }
    imported_only = {c["feature_id"] for c in cases} - built_on
    for code, (feature_id, fingerprint) in now.items():
        if feature_id in imported_only:
            continue  # never built on scenarios: its scenarios are shown as not covered, not as a change
        if code not in saved:
            reasons.append((feature_id, f"{code} was added after {subject}."))
        elif saved[code][1] != fingerprint and code not in linked:
            reasons.append((feature_id, f"{code} changed after {subject}."))
    for code, (feature_id, _) in saved.items():
        if code not in now and code not in linked:
            reasons.append((feature_id, f"{code} was removed after {subject}."))
    return reasons


def _feature_rows(
    session: Session, case_set: TestCaseSet, cases: list, scenarios: list, tagged: list[tuple[int | None, str]]
) -> list[dict[str, Any]]:
    """One row per feature that has scenarios or test cases: how many cases, its own status and review reasons."""
    with_scenarios = {s["feature_id"] for s in scenarios}
    rows = []
    for feature in features.list_features(session, case_set.project_id):
        count = sum(1 for c in cases if c["feature_id"] == feature.id)
        if not count and feature.id not in with_scenarios:
            continue
        reasons = [reason for fid, reason in tagged if fid in (feature.id, None)]
        status = (
            PlanStatus.APPROVED.value if feature.id in case_set.approved_features and count
            else PlanStatus.DRAFT.value if count else "Not started"
        )  # fmt: skip
        reasons = reasons if count else []  # a feature with no cases yet has nothing to review
        rows.append({"feature_id": feature.id, "name": feature.name, "test_cases": count, "status": status,
                     "needs_review": bool(reasons), "review_reasons": reasons})  # fmt: skip
    return rows


def _row(details: dict[str, Any], feature_id: int | None) -> dict[str, Any]:
    """The whole set as one row (feature_id None), or one feature's row."""
    if feature_id is None:
        return {"status": details["status"].value, "needs_review": details["needs_review"],
                "review_reasons": details["review_reasons"], "test_cases": len(details["test_cases"])}  # fmt: skip
    found = [row for row in details["features"] if row["feature_id"] == feature_id]
    empty = {"status": "Not started", "needs_review": False, "review_reasons": [], "test_cases": 0}
    return found[0] if found else empty


def _sync_status(session: Session, case_set: TestCaseSet) -> None:
    """Approved when every feature that has test cases is approved; otherwise Draft."""
    session.flush()
    needed = {c["feature_id"] for c in describe(session, case_set)["test_cases"]}
    done = bool(needed) and needed <= set(case_set.approved_features)
    if done and case_set.status != PlanStatus.APPROVED:
        case_set.status, case_set.approved_at = PlanStatus.APPROVED, utc_now()
    elif not done:
        case_set.status, case_set.approved_at = PlanStatus.DRAFT, None
    session.add(case_set)


def _current_scenarios(session: Session, scenario_set: ScenarioSet | None) -> list[dict[str, Any]]:
    return scenario_service.describe(session, scenario_set)["scenarios"] if scenario_set else []


def _prints(scenarios: list[dict[str, Any]]) -> dict[str, list[Any]]:
    """{scenario code: [feature id, fingerprint of what the scenario says]}."""
    found = {}
    for s in scenarios:
        kind, priority = (str(getattr(s[k], "value", s[k])) for k in ("type", "priority"))
        covers = [link["code"] for link in s["requirements"]]
        parts = [s["module"], s["title"], s["description"], kind, priority, covers]
        found[s["code"]] = [s["feature_id"], hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]]
    return found


def _saved_prints(session: Session, case_set: TestCaseSet) -> dict[str, list[Any]]:
    """The set's record of its scenarios. An older set has none: it is worked out from the scenarios it was built on."""
    if case_set.scenario_prints:
        return case_set.scenario_prints
    baseline = session.get(ScenarioSet, case_set.scenario_set_id) if case_set.scenario_set_id else None
    return _prints(_current_scenarios(session, baseline)) if baseline else {}


def _scenario_feature(
    session: Session, project_id: int, scenario_code: str, fallback_codes: list[str] | None = None
) -> int | None:
    """The feature of a scenario in today's scenarios (or of the given requirement codes if it is gone)."""
    snapshot = _scenario_snapshots(session, _latest_scenario_set(session, project_id)).get(scenario_code)
    codes = snapshot["requirement_codes"] if snapshot else fallback_codes or []
    feature_of = {r.code: r.feature_id for r in _requirements(session, project_id)}
    return feature_of.get(codes[0]) if codes else None


def _feature_of(session: Session, project_id: int, case: TestCase) -> int | None:
    """One case's feature (see _case_features)."""
    if not case.scenario_code:
        return case.feature_id
    found = _scenario_feature(session, project_id, case.scenario_code, case.requirement_codes)
    return found if found is not None else case.feature_id


def _what_changed(link: dict[str, Any]) -> str:
    changes = []
    if link["title"] != link["current_title"]:
        changes.append(f'title "{link["title"]}" is now "{link["current_title"]}"')
    if link["requirement_codes"] != link["current_requirement_codes"]:
        before, after = ", ".join(link["requirement_codes"]), ", ".join(link["current_requirement_codes"])
        changes.append(f"requirements {before or 'none'} are now {after or 'none'}")
    return " and ".join(changes)


def _editable_set(session: Session, project_id: int, touched: set[int | None]) -> TestCaseSet:
    """Where an edit to these features goes: the current version, unless one of them is approved in it.

    Then a new draft copy is made (results included), so an approved version is never changed. The copy keeps the
    approvals of the features the edit does not touch.
    """
    current = latest_set(session, project_id)
    if current.status == PlanStatus.DRAFT and not touched & set(current.approved_features):
        return current
    copy = TestCaseSet(
        project_id=project_id,
        version=current.version + 1,
        warnings=[],
        provider="manual",
        scenario_set_id=current.scenario_set_id,
        built_from=current.built_from,
        scenario_prints=_saved_prints(session, current),
        approved_features=[f for f in current.approved_features if f not in touched],
    )
    session.add(copy)
    session.flush()
    for case in _cases(session, current.id):
        session.add(TestCase(**case.model_dump(exclude={"id", "set_id"}), set_id=copy.id))
    _sync_status(session, copy)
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
        "fields": clean_fields(fields.get("fields") or {}),
    }


def _own_format(session: Session, project: Project) -> dict[str, Any] | None:
    """The team's own format for the AI, or None for the industry standard (the agent's plain rules)."""
    fmt = formats.for_project(session, project)
    return fmt if fmt["id"] is not None else None


def clean_fields(fields: dict[str, Any]) -> dict[str, str]:
    """Extra column values: text keys and values, empty values dropped, at most MAX_FIELDS."""
    found = {}
    for key, value in fields.items():
        name, text = str(key).strip()[:80], str(value if value is not None else "").strip()[:5000]
        if name and text and len(found) < MAX_FIELDS:
            found[name] = text
    return found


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
