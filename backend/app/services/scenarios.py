"""Test scenarios: generate with the agent, read with link checks, edit, approve. The server enforces the gates."""

from typing import Any

from sqlmodel import Session, func, select

from ..agents import scenarios as agent
from ..ai.base import AIProvider
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.scenario import Priority, Scenario, ScenarioRequirement, ScenarioSet, ScenarioType
from ..models.test_plan import PlanStatus, TestPlan
from . import built_from, workflow
from .projects import get_project


class ScenarioSetNotFoundError(Exception):
    pass


class ScenarioNotFoundError(Exception):
    pass


NO_REQUIREMENTS = "There are no requirements yet. Run the Requirement Analysis first."


class ScenarioBlockedError(workflow.BlockedError):
    """Not allowed right now. str(error) is safe to show to the user."""


class ScenarioInvalidError(Exception):
    """The request names something that does not exist. str(error) is safe to show to the user."""


# ---- reading ----


def latest_set(session: Session, project_id: int) -> ScenarioSet:
    get_project(session, project_id)
    query = select(ScenarioSet).where(ScenarioSet.project_id == project_id).order_by(ScenarioSet.version.desc())
    scenario_set = session.exec(query.limit(1)).first()
    if scenario_set is None:
        raise ScenarioSetNotFoundError(project_id)
    return scenario_set


def versions(session: Session, project_id: int) -> list[ScenarioSet]:
    get_project(session, project_id)
    query = select(ScenarioSet).where(ScenarioSet.project_id == project_id).order_by(ScenarioSet.version.desc())
    return list(session.exec(query).all())


def describe(session: Session, scenario_set: ScenarioSet) -> dict[str, Any]:
    """The set with its scenarios, each link checked against today's requirements, and why it needs review."""
    project = get_project(session, scenario_set.project_id)
    current = {r.code: r.title for r in _requirements(session, project.id)}
    scenarios = []
    for scenario in _scenarios(session, scenario_set.id):
        links = []
        for link in _links(session, scenario.id):
            now = current.get(link.requirement_code)
            state = "missing" if now is None else "ok" if now == link.requirement_title else "changed"
            links.append({"code": link.requirement_code, "title": link.requirement_title, "state": state,
                          "current_title": now or ""})  # fmt: skip
        scenarios.append({**scenario.model_dump(exclude={"id", "set_id"}), "requirements": links})

    covered = {link["code"] for s in scenarios for link in s["requirements"]}
    reasons = _review_reasons(session, scenario_set, project, scenarios)
    return {
        **scenario_set.model_dump(),
        "needs_review": bool(reasons),
        "review_reasons": reasons,
        "uncovered": [code for code in current if code not in covered],
        "scenarios": scenarios,
    }


# ---- generating ----


def generate(session: Session, project_id: int, provider: AIProvider, accept_warnings: bool = False) -> ScenarioSet:
    """Draft a new set from the requirements and the QA plan. Nothing is saved if the AI fails.

    An unapproved plan or requirements are warnings (blocks in guided mode). With no plan at all the scenarios are
    made from the requirements alone.
    """
    project = get_project(session, project_id)
    plan = _inputs(session, project, accept_warnings)
    requirements = _requirements(session, project_id)
    data = agent.ScenarioInput(
        project_name=project.name,
        requirements=[
            {"code": r.code, "module": r.module, "type": r.type, "title": r.title, "description": r.description}
            for r in requirements
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer}
            for q in _answered(session, project_id)
        ],
        plan_sections=[s for s in plan.sections if s["key"] in agent.PLAN_SECTIONS_USED] if plan else [],
    )
    result = agent.generate(provider, data)  # slow: the AI call happens here

    titles = {r.code: r.title for r in requirements}
    scenario_set = ScenarioSet(
        project_id=project_id,
        version=_next_version(session, project_id),
        warnings=result["warnings"],
        provider=provider.name,
        model=getattr(provider, "model", ""),
        plan_id=plan.id if plan else None,
        requirements_approved_at=project.requirements_approved_at,
        built_from=built_from.record(built_from.requirements(project), built_from.plan(plan)),
    )
    session.add(scenario_set)
    session.flush()  # gives the set its id, inside the same transaction
    for item in result["scenarios"]:
        _add_scenario(session, scenario_set.id, item["code"], item, {c: titles[c] for c in item["requirement_codes"]})
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


# ---- editing ----


def add_scenario(session: Session, project_id: int, fields: dict[str, Any]) -> ScenarioSet:
    titles = _known_titles(session, project_id, fields["requirement_codes"])
    scenario_set = _editable_set(session, project_id)
    taken = [s.code for s in _scenarios(session, scenario_set.id)]
    code = f"TS-{max((int(c.split('-')[1]) for c in taken), default=0) + 1:03d}"
    _add_scenario(session, scenario_set.id, code, fields, titles)
    session.commit()
    return scenario_set


def update_scenario(session: Session, project_id: int, code: str, changes: dict[str, Any]) -> ScenarioSet:
    """Change a scenario. Saving its requirement codes refreshes their snapshots, which is how a link is reviewed."""
    titles = (
        _known_titles(session, project_id, changes["requirement_codes"]) if "requirement_codes" in changes else None
    )
    _find_scenario(session, latest_set(session, project_id), code)  # 404 before anything is copied
    scenario_set = _editable_set(session, project_id)
    scenario = _find_scenario(session, scenario_set, code)
    for field in ("module", "title", "description", "type", "priority"):
        if field in changes:
            setattr(scenario, field, changes[field])
    session.add(scenario)
    if titles is not None:
        for link in _links(session, scenario.id):
            session.delete(link)
        session.flush()
        for requirement_code, title in titles.items():
            session.add(ScenarioRequirement(scenario_id=scenario.id, requirement_code=requirement_code,
                                            requirement_title=title))  # fmt: skip
    session.commit()
    return scenario_set


def delete_scenario(session: Session, project_id: int, code: str) -> ScenarioSet:
    _find_scenario(session, latest_set(session, project_id), code)
    scenario_set = _editable_set(session, project_id)
    session.delete(_find_scenario(session, scenario_set, code))
    session.commit()
    return scenario_set


def mark_reviewed(session: Session, project_id: int, accept_warnings: bool = False) -> ScenarioSet:
    """A person confirms the scenarios still hold after the requirements or plan changed.

    Allowed only when every link matches today's requirements (re-save a changed link to review it). The set then
    moves onto the current plan and requirements approval. An approved set is kept; the result is a new draft.
    """
    project = get_project(session, project_id)
    plan = _inputs(session, project, accept_warnings)
    current = latest_set(session, project_id)
    details = describe(session, current)
    if not details["needs_review"]:
        raise ScenarioBlockedError(
            "Nothing to review: these scenarios already match the current plan and requirements."
        )
    links = [link for s in details["scenarios"] for link in s["requirements"]]
    unresolved = sorted({link["code"] for link in links if link["state"] != "ok"})
    if unresolved:
        raise ScenarioBlockedError(
            f"Review the links to {', '.join(unresolved)} first: edit each scenario that covers them and save it."
        )
    scenario_set = _editable_set(session, project_id)
    scenario_set.plan_id = plan.id if plan else None
    scenario_set.requirements_approved_at = project.requirements_approved_at
    scenario_set.built_from = built_from.record(built_from.requirements(project), built_from.plan(plan))
    session.add(scenario_set)
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


def approve(session: Session, project_id: int, accept_warnings: bool = False) -> ScenarioSet:
    project = get_project(session, project_id)
    scenario_set = latest_set(session, project_id)
    if scenario_set.status == PlanStatus.APPROVED:
        raise ScenarioBlockedError(f"Scenarios v{scenario_set.version} are already approved.")
    _inputs(session, project, accept_warnings)
    details = describe(session, scenario_set)
    if details["needs_review"]:
        raise ScenarioBlockedError("These scenarios need review: " + " ".join(details["review_reasons"]))
    if not details["scenarios"]:
        raise ScenarioBlockedError("There are no scenarios to approve.")
    scenario_set.status = PlanStatus.APPROVED
    scenario_set.approved_at = utc_now()
    session.add(scenario_set)
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


# ---- helpers ----


def check_inputs(session: Session, project: Project) -> tuple[str | None, list[str], TestPlan | None]:
    """(a reason scenarios can never be made now, or None; warnings a person may accept; the plan they would use).

    Unapproved requirements, and a plan that is missing, not approved or out of date, are warnings. No requirements
    at all is a block. With no plan the scenarios are made from the requirements alone.
    """
    count = session.exec(
        select(func.count()).select_from(Requirement).where(Requirement.project_id == project.id)
    ).one()
    if not count:
        return NO_REQUIREMENTS, [], None
    warnings = []
    if project.requirements_approved_at is None:
        warnings.append("Approve the requirements first.")
    plan = session.exec(
        select(TestPlan).where(TestPlan.project_id == project.id).order_by(TestPlan.version.desc()).limit(1)
    ).first()
    if plan is None or plan.status != PlanStatus.APPROVED:
        warnings.append("Approve the QA plan first. Scenarios are built on the approved plan.")
    elif plan.requirements_approved_at != project.requirements_approved_at:
        warnings.append("The QA plan needs review because the requirements changed. Update it first.")
    return None, warnings, plan


def _inputs(session: Session, project: Project, accept_warnings: bool) -> TestPlan | None:
    """The plan the scenarios are built on (none if there is no plan), after checking the inputs are ready.

    Warnings are accepted in flexible mode and are locks in guided mode; a block is never accepted.
    """
    blocked, warnings, plan = check_inputs(session, project)
    if blocked:
        raise ScenarioBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, ScenarioBlockedError)
    return plan


def _review_reasons(session: Session, scenario_set: ScenarioSet, project: Project, scenarios: list) -> list[str]:
    reasons = []
    if scenario_set.requirements_approved_at != project.requirements_approved_at:
        reasons.append("The requirements were approved again after these scenarios were made.")
    latest_plan = session.exec(
        select(TestPlan).where(TestPlan.project_id == project.id).order_by(TestPlan.version.desc()).limit(1)
    ).first()
    if scenario_set.plan_id is not None and (latest_plan is None or latest_plan.id != scenario_set.plan_id):
        reasons.append("The QA plan changed after these scenarios were made.")  # none if made without a plan
    for scenario in scenarios:
        for link in scenario["requirements"]:
            if link["state"] == "missing":
                reasons.append(f"{scenario['code']} covers {link['code']}, which no longer exists.")
            elif link["state"] == "changed":
                reasons.append(
                    f"{scenario['code']} covers {link['code']}, which changed from "
                    f'"{link["title"]}" to "{link["current_title"]}".'
                )
    return reasons


def _editable_set(session: Session, project_id: int) -> ScenarioSet:
    """The current set if it is a draft; otherwise a new draft copy, so an approved set is never changed."""
    current = latest_set(session, project_id)
    if current.status == PlanStatus.DRAFT:
        return current
    copy = ScenarioSet(
        project_id=project_id,
        version=current.version + 1,
        warnings=[],
        provider="manual",
        plan_id=current.plan_id,
        requirements_approved_at=current.requirements_approved_at,
        built_from=current.built_from,
    )
    session.add(copy)
    session.flush()
    for scenario in _scenarios(session, current.id):
        titles = {link.requirement_code: link.requirement_title for link in _links(session, scenario.id)}
        _add_scenario(session, copy.id, scenario.code, scenario.model_dump(), titles)
    session.flush()
    return copy


def _add_scenario(session: Session, set_id: int, code: str, fields: dict[str, Any], titles: dict[str, str]) -> None:
    scenario = Scenario(
        set_id=set_id,
        code=code,
        module=fields.get("module") or "General",
        title=fields["title"],
        description=fields.get("description", ""),
        type=ScenarioType(fields.get("type", ScenarioType.POSITIVE)),
        priority=Priority(fields.get("priority", Priority.MEDIUM)),
    )
    session.add(scenario)
    session.flush()
    for requirement_code, title in titles.items():
        session.add(ScenarioRequirement(scenario_id=scenario.id, requirement_code=requirement_code,
                                        requirement_title=title))  # fmt: skip


def _known_titles(session: Session, project_id: int, codes: list[str]) -> dict[str, str]:
    """Today's titles for the given codes, in the given order. Any unknown code is refused."""
    current = {r.code: r.title for r in _requirements(session, project_id)}
    wanted = list(dict.fromkeys(code.strip().upper() for code in codes))
    unknown = [code for code in wanted if code not in current]
    if unknown:
        raise ScenarioInvalidError(f"Unknown requirement: {', '.join(unknown)}.")
    return {code: current[code] for code in wanted}


def _find_scenario(session: Session, scenario_set: ScenarioSet, code: str) -> Scenario:
    query = select(Scenario).where(Scenario.set_id == scenario_set.id, Scenario.code == code.strip().upper())
    scenario = session.exec(query).first()
    if scenario is None:
        raise ScenarioNotFoundError(code)
    return scenario


def _requirements(session: Session, project_id: int) -> list[Requirement]:
    query = select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.code)
    return list(session.exec(query).all())


def _answered(session: Session, project_id: int) -> list[Question]:
    query = select(Question).where(Question.project_id == project_id, Question.status == QuestionStatus.ANSWERED)
    return list(session.exec(query.order_by(Question.code)).all())


def _scenarios(session: Session, set_id: int) -> list[Scenario]:
    """In number order: TS-999 before TS-1000 (plain text order would put TS-1000 first)."""
    query = select(Scenario).where(Scenario.set_id == set_id)
    return list(session.exec(query.order_by(func.length(Scenario.code), Scenario.code)).all())


def _links(session: Session, scenario_id: int) -> list[ScenarioRequirement]:
    query = select(ScenarioRequirement).where(ScenarioRequirement.scenario_id == scenario_id)
    return list(session.exec(query.order_by(ScenarioRequirement.id)).all())


def _next_version(session: Session, project_id: int) -> int:
    highest = session.exec(select(func.max(ScenarioSet.version)).where(ScenarioSet.project_id == project_id)).one()
    return (highest or 0) + 1
