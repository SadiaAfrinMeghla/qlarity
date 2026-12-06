"""QA test plans: generate with the agent, read, edit a section, approve. The server enforces the gates.

The plan is written early and kept up to date, as a QA lead does:
- v1 as soon as the requirements are approved, with effort estimated from the requirements of each feature;
- a new version once test cases are approved, with the real number of test cases for those features;
- a new version whenever the scope changes, e.g. a new feature.
Each version has a "Test Design Status" section saying, per feature, whether its numbers are real or estimated, and
from the second version on a "Changes since" section. Both are written in code from the database, never by the AI.
"""

from typing import Any

from sqlmodel import Session, func, select

from ..agents import qa_plan
from ..ai.base import AIProvider
from ..models.analysis import Analysis
from ..models.feature import Feature
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.test_case import TestCase, TestCaseSet
from ..models.test_plan import PlanStatus, TestPlan
from . import built_from, fingerprints, workflow
from . import test_cases as case_service
from .projects import get_project

CHANGES_KEY = "changes"  # the section the app writes from the second version on
STATUS_KEY = "design_status"  # the section the app writes in every version
SECTION_KEYS = {key for key, _, _ in qa_plan.SECTIONS} | {CHANGES_KEY, STATUS_KEY}
NO_REQUIREMENTS = "There are no requirements yet. Run the Requirement Analysis first."
REQUIREMENTS_FIRST = "Approve the requirements first. The QA plan is based on approved requirements."
NOW_APPROVED = "Test cases were approved after this plan was made. Update the plan to use the real numbers."


class PlanNotFoundError(Exception):
    pass


class SectionNotFoundError(Exception):
    pass


class PlanBlockedError(workflow.BlockedError):
    """The plan cannot be generated or approved right now. str(error) is safe to show to the user."""


def review_reasons(session: Session, plan: TestPlan) -> list[str]:
    """Why this plan is out of date: requirements changed, were removed or added, or the test cases changed."""
    reasons = fingerprints.reasons(
        plan.requirement_fingerprints, fingerprints.current(session, plan.project_id), "the plan was made"
    )
    entry = _test_case_entry(plan)
    latest = _latest_case_set(session, plan.project_id)
    real = set(entry.get("actual_features", [])) if entry else set()  # features the plan already had real numbers for
    if entry is not None and (latest is None or latest.id != entry["id"]):
        reasons.append("The test cases changed after the plan was made.")
    elif latest is not None and (entry is None or "actual_features" in entry) and set(latest.approved_features) - real:
        reasons.append(NOW_APPROVED)  # made on estimates, and now there are real numbers
    return reasons


def needs_review(session: Session, plan: TestPlan) -> bool:
    return bool(review_reasons(session, plan))


def check_inputs(session: Session, project: Project) -> tuple[str | None, list[str], TestCaseSet | None]:
    """(a reason the plan can never be made now, or None; warnings a person may accept; the test cases to use).

    No requirements at all is a block; unapproved requirements are a warning (a lock in guided mode). Test cases are
    never needed: a feature without approved test cases is planned on an estimate from its requirements.
    """
    count = session.exec(
        select(func.count()).select_from(Requirement).where(Requirement.project_id == project.id)
    ).one()
    if not count:
        return NO_REQUIREMENTS, [], None
    warnings = [REQUIREMENTS_FIRST] if project.requirements_approved_at is None else []
    return None, warnings, _latest_case_set(session, project.id)


def generate(
    session: Session, project_id: int, provider: AIProvider, notes: str = "", accept_warnings: bool = False
) -> TestPlan:
    """Draft a new plan version from the requirements and test cases. Nothing is saved if the AI fails."""
    project = get_project(session, project_id)
    blocked, warnings, case_set = check_inputs(session, project)
    if blocked:
        raise PlanBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, PlanBlockedError)

    data = _plan_input(session, project, notes, case_set)
    result = qa_plan.plan(provider, data)  # slow: the AI call happens here
    prints = fingerprints.current(session, project_id)
    previous = _latest_or_none(session, project_id)
    sections = [*result["sections"], _status_section(data.features)]
    if previous is not None:
        sections = [*sections, _changes_section(session, project_id, previous, prints, case_set)]
    plan = TestPlan(
        project_id=project_id,
        version=_next_version(session, project_id),
        sections=sections,
        warnings=result["warnings"],
        notes=notes,
        provider=provider.name,
        model=getattr(provider, "model", ""),
        requirements_approved_at=project.requirements_approved_at,
        requirement_fingerprints=prints,
        built_from=built_from.record(built_from.requirements(project), _cases_entry(case_set, data.features)),
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def latest(session: Session, project_id: int) -> TestPlan:
    get_project(session, project_id)
    query = select(TestPlan).where(TestPlan.project_id == project_id).order_by(TestPlan.version.desc()).limit(1)
    plan = session.exec(query).first()
    if plan is None:
        raise PlanNotFoundError(project_id)
    return plan


def versions(session: Session, project_id: int) -> list[TestPlan]:
    get_project(session, project_id)
    query = select(TestPlan).where(TestPlan.project_id == project_id).order_by(TestPlan.version.desc())
    return list(session.exec(query).all())


def update_section(session: Session, project_id: int, key: str, body: str) -> TestPlan:
    """Edit one section. A draft is changed in place; an approved plan is kept, and the edit becomes a new draft."""
    if key not in SECTION_KEYS:
        raise SectionNotFoundError(key)
    current = latest(session, project_id)
    if key not in {s["key"] for s in current.sections}:
        raise SectionNotFoundError(key)  # e.g. "changes" on a first version, or an older plan's missing section
    sections = [{**s, "body": body} if s["key"] == key else s for s in current.sections]
    if sections == current.sections:
        return current  # nothing changed

    known = {r.code for r in session.exec(select(Requirement).where(Requirement.project_id == project_id)).all()}
    warnings = qa_plan.code_warnings(sections, known)
    if current.status == PlanStatus.DRAFT:
        current.sections, current.warnings = sections, warnings
        plan = current
    else:
        plan = TestPlan(
            project_id=project_id,
            version=current.version + 1,
            sections=sections,
            warnings=warnings,
            notes=current.notes,
            provider="manual",
            requirements_approved_at=current.requirements_approved_at,
            requirement_fingerprints=current.requirement_fingerprints,
            built_from=current.built_from,
        )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def approve(session: Session, project_id: int, accept_warnings: bool = False) -> TestPlan:
    project = get_project(session, project_id)
    plan = latest(session, project_id)
    if plan.status == PlanStatus.APPROVED:
        raise PlanBlockedError(f"Plan v{plan.version} is already approved.")
    warnings = []
    if project.requirements_approved_at is None:
        warnings.append("The requirements are not approved. Approve them before approving the plan.")
    else:
        reasons = review_reasons(session, plan)
        if reasons:
            warnings.append(f"{' '.join(reasons)} Generate the plan again.")
    workflow.enforce(project, warnings, accept_warnings, PlanBlockedError)  # a plan on estimates can be approved
    plan.status = PlanStatus.APPROVED
    plan.approved_at = utc_now()
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _plan_input(session: Session, project: Project, notes: str, case_set: TestCaseSet | None) -> qa_plan.PlanInput:
    """Everything the agent may see, read from the database."""
    analysis = session.exec(
        select(Analysis).where(Analysis.project_id == project.id).order_by(Analysis.id.desc()).limit(1)
    ).first()
    result = analysis.result if analysis else {}
    requirements = _requirements(session, project.id)
    answered = session.exec(
        select(Question)
        .where(Question.project_id == project.id, Question.status == QuestionStatus.ANSWERED)
        .order_by(Question.code)
    ).all()
    return qa_plan.PlanInput(
        project_name=project.name,
        objective=result.get("objective", ""),
        summary=result.get("summary", ""),
        requirements=[
            {"code": r.code, "module": r.module, "type": r.type, "title": r.title, "description": r.description}
            for r in requirements
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer} for q in answered
        ],
        notes=notes,
        features=_feature_summary(session, project.id, requirements, case_set),
    )


def _feature_summary(
    session: Session, project_id: int, requirements: list[Requirement], case_set: TestCaseSet | None
) -> list[dict[str, Any]]:
    """Per feature: its requirement codes, and its real numbers of scenarios and test cases (by priority).

    Only approved test cases that need no review count as real ("actual"). Any other feature is planned on an
    estimate from its requirements ("estimate"), with `reason` saying why. Counted in code, never by the AI.
    """
    details = case_service.describe(session, case_set) if case_set else {"test_cases": [], "features": []}
    rows = {row["feature_id"]: row for row in details["features"]}
    summary = []
    for feature in _features(session, project_id):
        codes = [r.code for r in requirements if r.feature_id == feature.id]
        row = rows.get(feature.id)
        if not codes and not (row and row["test_cases"]):
            continue
        actual = row is not None and row["status"] == PlanStatus.APPROVED.value and not row["needs_review"]
        mine = [c for c in details["test_cases"] if c["feature_id"] == feature.id] if actual else []
        reason = (
            "" if actual
            else "test cases need review" if row and row["needs_review"]
            else "test cases not approved yet" if row and row["test_cases"]
            else "test cases not designed yet"
        )  # fmt: skip
        summary.append({
            "feature_id": feature.id,
            "name": feature.name,
            "requirements": codes,
            "basis": "actual" if actual else "estimate",
            "reason": reason,
            "scenarios": len({c["scenario"]["code"] for c in mine if c["scenario"]["code"]}),
            "test_cases": len(mine),
            "by_priority": {p: sum(1 for c in mine if c["priority"].value == p) for p in ("High", "Medium", "Low")},
        })  # fmt: skip
    return summary


def _status_section(features: list[dict[str, Any]]) -> dict[str, str]:
    """A table of where each feature's numbers come from: real test cases, or an estimate from requirements."""
    lines = ["| Feature | Requirements | Scenarios | Test cases | Effort based on |", "|---|---|---|---|---|"]
    for f in features:
        if f["basis"] == "actual":
            lines.append(f"| {f['name']} | {len(f['requirements'])} | {f['scenarios']} | {f['test_cases']} "
                         "| Approved test cases |")  # fmt: skip
        else:
            lines.append(f"| {f['name']} | {len(f['requirements'])} | - | - | Estimate ({f['reason']}) |")
    real = [f for f in features if f["basis"] == "actual"]
    lines.append(f"| **Total** | {sum(len(f['requirements']) for f in features)} | {sum(f['scenarios'] for f in real)} "
                 f"| {sum(f['test_cases'] for f in real)} | |")  # fmt: skip
    estimated = [f["name"] for f in features if f["basis"] == "estimate"]
    lines.append("")
    lines.append(
        f"Estimated: {', '.join(estimated)}. Update the plan once their test cases are approved."
        if estimated
        else "Every feature's numbers come from approved test cases."
    )
    return {"key": STATUS_KEY, "title": "Test Design Status", "body": "\n".join(lines)}


def _changes_section(
    session: Session, project_id: int, previous: TestPlan, prints: dict[str, str], case_set: TestCaseSet | None
) -> dict[str, str]:
    """What changed since the previous plan version, worked out in code from the saved fingerprints."""
    before = previous.requirement_fingerprints
    requirements = {r.code: r for r in _requirements(session, project_id)}
    names = {f.id: f.name for f in _features(session, project_id)}
    added = [code for code in prints if code not in before]
    changed = [code for code in prints if code in before and before[code] != prints[code]]
    removed = [code for code in before if code not in prints]

    def label(code: str) -> str:
        r = requirements[code]
        return f"{code} {r.title} ({names.get(r.feature_id, 'no feature')})"

    new_features = [
        name
        for fid, name in names.items()
        if (codes := [c for c, r in requirements.items() if r.feature_id == fid]) and all(c in added for c in codes)
    ]
    lines = []
    if new_features:
        lines.append(f"- New features: {', '.join(new_features)}.")
    if added:
        lines.append(f"- New requirements: {'; '.join(label(c) for c in added)}.")
    if changed:
        lines.append(f"- Changed requirements: {'; '.join(label(c) for c in changed)}.")
    if removed:
        lines.append(f"- Removed requirements: {', '.join(removed)}.")
    old_set = _test_case_set_id(previous)
    if case_set is not None and old_set != case_set.id:
        old = session.get(TestCaseSet, old_set) if old_set else None
        was = f"v{old.version} ({_count_cases(session, old.id)} test cases)" if old else "none"
        lines.append(f"- Test cases: {was} -> v{case_set.version} ({_count_cases(session, case_set.id)} test cases).")
    if not lines:
        lines.append("- No requirement or test case changes.")
    return {"key": CHANGES_KEY, "title": f"Changes since v{previous.version}", "body": "\n".join(lines)}


def _test_case_set_id(plan: TestPlan) -> int | None:
    """The test case set the plan was built on, from its "built from" record (None for older plans)."""
    entry = _test_case_entry(plan)
    return entry["id"] if entry else None


def _test_case_entry(plan: TestPlan) -> dict[str, Any] | None:
    return next((entry for entry in plan.built_from or [] if entry.get("type") == "test_cases"), None)


def _cases_entry(case_set: TestCaseSet | None, features: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The "built from" entry for the test cases, noting which features the plan has real numbers for."""
    entry = built_from.test_cases(case_set)
    if entry is not None:
        entry["actual_features"] = [f["feature_id"] for f in features if f["basis"] == "actual"]
    return entry


def _latest_case_set(session: Session, project_id: int) -> TestCaseSet | None:
    query = select(TestCaseSet).where(TestCaseSet.project_id == project_id).order_by(TestCaseSet.version.desc())
    return session.exec(query.limit(1)).first()


def _latest_or_none(session: Session, project_id: int) -> TestPlan | None:
    query = select(TestPlan).where(TestPlan.project_id == project_id).order_by(TestPlan.version.desc())
    return session.exec(query.limit(1)).first()


def _count_cases(session: Session, set_id: int) -> int:
    return session.exec(select(func.count()).select_from(TestCase).where(TestCase.set_id == set_id)).one()


def _requirements(session: Session, project_id: int) -> list[Requirement]:
    query = select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.code)
    return list(session.exec(query).all())


def _features(session: Session, project_id: int) -> list[Feature]:
    query = select(Feature).where(Feature.project_id == project_id).order_by(Feature.position, Feature.id)
    return list(session.exec(query).all())


def _next_version(session: Session, project_id: int) -> int:
    highest = session.exec(select(func.max(TestPlan.version)).where(TestPlan.project_id == project_id)).one()
    return (highest or 0) + 1
