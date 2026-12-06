"""Test scenarios: generate with the agent, read with link checks, edit, approve. The server enforces the gates."""

from typing import Any

from sqlmodel import Session, func, select

from ..agents import scenarios as agent
from ..ai.base import AIProvider
from ..models.project import Project, utc_now
from ..models.requirement import Question, QuestionStatus, Requirement
from ..models.scenario import Priority, Scenario, ScenarioRequirement, ScenarioSet, ScenarioType
from ..models.test_plan import PlanStatus
from . import approvals, built_from, features, fingerprints, workflow
from .projects import get_project


class ScenarioSetNotFoundError(Exception):
    pass


class ScenarioNotFoundError(Exception):
    pass


NO_REQUIREMENTS = "There are no requirements yet. Run the Requirement Analysis first."
NO_FEATURE_REQUIREMENTS = "This feature has no requirements yet. Analyse it first."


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
    requirements = _requirements(session, project.id)
    current = {r.code: r.title for r in requirements}
    feature_of = {r.code: r.feature_id for r in requirements}
    prints = fingerprints.current(session, project.id)
    scenarios = []
    for scenario in _scenarios(session, scenario_set.id):
        links = []
        for link in _links(session, scenario.id):
            now = current.get(link.requirement_code)
            same = (
                prints[link.requirement_code] == link.requirement_fingerprint
                if link.requirement_fingerprint and now is not None
                else now == link.requirement_title  # a link older than fingerprints
            )
            state = "missing" if now is None else "ok" if same else "changed"
            links.append({"code": link.requirement_code, "title": link.requirement_title, "state": state,
                          "current_title": now or ""})  # fmt: skip
        scenarios.append({**scenario.model_dump(exclude={"id", "set_id"}), "requirements": links,
                          "feature_id": _feature(links, feature_of)})  # fmt: skip

    covered = {link["code"] for s in scenarios for link in s["requirements"]}
    tagged = _review_reasons(scenario_set, scenarios, prints, feature_of)
    return {
        **scenario_set.model_dump(),
        "needs_review": bool(tagged),
        "review_reasons": [reason for _, reason in tagged],
        "uncovered": [code for code in current if code not in covered],
        "features": _feature_rows(session, project.id, scenario_set, scenarios, tagged, feature_of),
        "scenarios": scenarios,
    }


# ---- generating ----


def check_ready(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> list[Requirement]:
    """The requirements the scenarios would be made from, or the reason they cannot be made. Cheap: no AI."""
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])  # raises FeatureNotFoundError
    _inputs(session, project, accept_warnings, feature_id)
    return [r for r in _requirements(session, project_id) if feature_id in (None, r.feature_id)]


def generate(
    session: Session,
    project_id: int,
    provider: AIProvider,
    accept_warnings: bool = False,
    feature_id: int | None = None,
) -> ScenarioSet:
    """Draft a new set from the requirements. Nothing is saved if the AI fails.

    Unapproved requirements are a warning (a block in guided mode). With `feature_id`, only that feature's
    requirements go to the AI: its old scenarios are replaced, every other feature's scenarios are copied unchanged,
    and the new scenarios get codes after the highest the project has used, so no code is ever reused.
    """
    project = get_project(session, project_id)
    chosen = check_ready(session, project_id, accept_warnings, feature_id)
    codes = {r.code for r in chosen}
    data = agent.ScenarioInput(
        project_name=project.name,
        requirements=[
            {"code": r.code, "module": r.module, "type": r.type, "title": r.title, "description": r.description}
            for r in chosen
        ],
        answers=[
            {"requirement_code": q.requirement_code, "question": q.question, "answer": q.answer}
            for q in _answered(session, project_id)
            if feature_id is None or q.requirement_code in codes
        ],
        plan_sections=[],
    )
    result = agent.generate(provider, data)  # slow: the AI call happens here

    requirements = _requirements(session, project_id)
    titles = {r.code: r.title for r in requirements}
    feature_of = {r.code: r.feature_id for r in requirements}
    prints = fingerprints.current(session, project_id)
    previous = _latest_or_none(session, project_id) if feature_id is not None else None
    first = _highest_code(session, project_id) if feature_id is not None else 0
    baseline = prints  # what each requirement looked like when its feature's scenarios were made
    if previous is not None:  # the other features keep their own baseline, so their changes still show
        baseline = {code: (prints[code] if feature_of.get(code) == feature_id else saved)
                    for code, saved in previous.requirement_fingerprints.items() if code in prints}  # fmt: skip
        baseline.update({code: prints[code] for code in codes})
    scenario_set = ScenarioSet(
        project_id=project_id,
        version=_next_version(session, project_id),
        warnings=result["warnings"],
        provider=provider.name,
        model=getattr(provider, "model", ""),
        requirements_approved_at=project.requirements_approved_at,
        requirement_fingerprints=baseline,
        built_from=built_from.record(
            built_from.requirements(project, approvals.is_approved(session, project_id, feature_id))
        ),
        approved_features=[f for f in previous.approved_features if f != feature_id] if previous else [],
    )
    session.add(scenario_set)
    session.flush()  # gives the set its id, inside the same transaction
    if previous is not None:  # the other features' scenarios, exactly as they were
        for scenario in _scenarios(session, previous.id):
            links = _links(session, scenario.id)
            if _feature([{"code": link.requirement_code} for link in links], feature_of) == feature_id:
                continue
            _add_scenario(session, scenario_set.id, scenario.code, scenario.model_dump(),
                          {link.requirement_code: link.requirement_title for link in links},
                          {link.requirement_code: link.requirement_fingerprint for link in links})  # fmt: skip
    for number, item in enumerate(result["scenarios"], start=first + 1):
        code = f"TS-{number:03d}" if feature_id is not None else item["code"]
        _add_scenario(session, scenario_set.id, code, item, {c: titles[c] for c in item["requirement_codes"]}, prints)
    _sync_status(session, scenario_set)
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


# ---- editing ----


def add_scenario(session: Session, project_id: int, fields: dict[str, Any]) -> ScenarioSet:
    titles = _known_titles(session, project_id, fields["requirement_codes"])
    scenario_set = _editable_set(session, project_id, {_feature_of_codes(session, project_id, list(titles))})
    taken = [s.code for s in _scenarios(session, scenario_set.id)]
    code = f"TS-{max((int(c.split('-')[1]) for c in taken), default=0) + 1:03d}"
    _add_scenario(session, scenario_set.id, code, fields, titles, fingerprints.current(session, project_id))
    session.commit()
    return scenario_set


def update_scenario(session: Session, project_id: int, code: str, changes: dict[str, Any]) -> ScenarioSet:
    """Change a scenario. Saving its requirement codes refreshes their snapshots, which is how a link is reviewed."""
    titles = (
        _known_titles(session, project_id, changes["requirement_codes"]) if "requirement_codes" in changes else None
    )
    old = _find_scenario(session, latest_set(session, project_id), code)  # 404 before anything is copied
    touched = {_scenario_feature(session, project_id, old)}
    if titles is not None:
        touched.add(_feature_of_codes(session, project_id, list(titles)))
    scenario_set = _editable_set(session, project_id, touched)
    scenario = _find_scenario(session, scenario_set, code)
    for field in ("module", "title", "description", "type", "priority"):
        if field in changes:
            setattr(scenario, field, changes[field])
    session.add(scenario)
    if titles is not None:
        for link in _links(session, scenario.id):
            session.delete(link)
        session.flush()
        prints = fingerprints.current(session, project_id)
        for requirement_code, title in titles.items():
            session.add(ScenarioRequirement(scenario_id=scenario.id, requirement_code=requirement_code,
                                            requirement_title=title,
                                            requirement_fingerprint=prints[requirement_code]))  # fmt: skip
    session.commit()
    return scenario_set


def delete_scenario(session: Session, project_id: int, code: str) -> ScenarioSet:
    old = _find_scenario(session, latest_set(session, project_id), code)
    scenario_set = _editable_set(session, project_id, {_scenario_feature(session, project_id, old)})
    session.delete(_find_scenario(session, scenario_set, code))
    session.commit()
    return scenario_set


def mark_reviewed(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> ScenarioSet:
    """A person confirms the scenarios (all, or one feature's) still hold after the requirements changed.

    Allowed only when every link matches today's requirements (re-save a changed link to review it). The scenarios
    then move onto the current requirements. An approved version is kept; the result is a new draft.
    """
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])
    _inputs(session, project, accept_warnings, feature_id)
    details = describe(session, latest_set(session, project_id))
    row = _row(details, feature_id)
    if not row["needs_review"]:
        raise ScenarioBlockedError("Nothing to review: these scenarios already match the current requirements.")
    links = [link for s in _of(details["scenarios"], feature_id) for link in s["requirements"]]
    unresolved = sorted({link["code"] for link in links if link["state"] != "ok"})
    if unresolved:
        raise ScenarioBlockedError(
            f"Review the links to {', '.join(unresolved)} first: edit each scenario that covers them and save it."
        )
    touched = {f["feature_id"] for f in details["features"]} if feature_id is None else {feature_id}
    scenario_set = _editable_set(session, project_id, touched)
    prints = fingerprints.current(session, project_id)
    feature_of = {r.code: r.feature_id for r in _requirements(session, project_id)}
    scenario_set.plan_id = None  # the plan now comes after the test cases
    scenario_set.requirements_approved_at = project.requirements_approved_at
    if feature_id is None:
        scenario_set.requirement_fingerprints = prints
    else:
        kept = {c: v for c, v in scenario_set.requirement_fingerprints.items() if feature_of.get(c) != feature_id}
        scenario_set.requirement_fingerprints = {**kept, **{c: v for c, v in prints.items()
                                                           if feature_of.get(c) == feature_id}}  # fmt: skip
    scenario_set.built_from = built_from.record(
        built_from.requirements(project, approvals.is_approved(session, project_id, feature_id))
    )
    session.add(scenario_set)
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


def approve(
    session: Session, project_id: int, accept_warnings: bool = False, feature_id: int | None = None
) -> ScenarioSet:
    """Approve every feature's scenarios, or only one feature's (`feature_id`)."""
    project = get_project(session, project_id)
    if feature_id is not None:
        features.check_feature_ids(session, project_id, [feature_id])
    scenario_set = latest_set(session, project_id)
    details = describe(session, scenario_set)
    row = _row(details, feature_id)
    if row["status"] == PlanStatus.APPROVED.value:
        raise ScenarioBlockedError(
            f"Scenarios v{scenario_set.version} are already approved."
            if feature_id is None
            else "This feature's scenarios are already approved."
        )
    _inputs(session, project, accept_warnings, feature_id)
    if row["needs_review"]:
        raise ScenarioBlockedError("These scenarios need review: " + " ".join(row["review_reasons"]))
    if not row["scenarios"]:
        raise ScenarioBlockedError(
            "There are no scenarios to approve." if feature_id is None else "This feature has no scenarios to approve."
        )
    chosen = {f["feature_id"] for f in details["features"] if f["scenarios"]} if feature_id is None else {feature_id}
    scenario_set.approved_features = sorted(set(scenario_set.approved_features) | chosen)
    _sync_status(session, scenario_set)
    session.commit()
    session.refresh(scenario_set)
    return scenario_set


# ---- helpers ----


def check_inputs(session: Session, project: Project, feature_id: int | None = None) -> tuple[str | None, list[str]]:
    """(a reason scenarios can never be made now, or None; warnings a person may accept).

    Unapproved requirements are a warning. No requirements at all is a block. With `feature_id`, only that
    feature's requirements count. The QA plan is not an input: it is written after the test cases.
    """
    query = select(func.count()).select_from(Requirement).where(Requirement.project_id == project.id)
    if feature_id is not None:
        query = query.where(Requirement.feature_id == feature_id)
    if not session.exec(query).one():
        return (NO_REQUIREMENTS if feature_id is None else NO_FEATURE_REQUIREMENTS), []
    if approvals.is_approved(session, project.id, feature_id):
        return None, []
    which = "the requirements" if feature_id is None else "this feature's requirements"
    return None, [f"Approve {which} first."]


def _inputs(session: Session, project: Project, accept_warnings: bool, feature_id: int | None = None) -> None:
    """Check the inputs are ready. Warnings are accepted in flexible mode and are locks in guided mode."""
    blocked, warnings = check_inputs(session, project, feature_id)
    if blocked:
        raise ScenarioBlockedError(blocked)
    workflow.enforce(project, warnings, accept_warnings, ScenarioBlockedError)


def _feature(links: list[dict[str, Any]], feature_of: dict[str, int | None]) -> int | None:
    """A scenario belongs to the feature of the first requirement it covers (None if that requirement is gone)."""
    return feature_of.get(links[0]["code"]) if links else None


def _review_reasons(
    scenario_set: ScenarioSet, scenarios: list, prints: dict[str, str], feature_of: dict[str, int | None]
) -> list[tuple[int | None, str]]:
    """(feature id, sentence) for each reason the scenarios need review, so each feature sees only its own."""
    reasons = [
        (feature_of.get(reason.split()[0]), reason)
        for reason in fingerprints.reasons(scenario_set.requirement_fingerprints, prints, "these scenarios were made")
        if "was added" in reason  # a changed or removed requirement is reported on the scenario that covers it
    ]
    for scenario in scenarios:
        for link in scenario["requirements"]:
            if link["state"] == "missing":
                gone = f"{scenario['code']} covers {link['code']}, which no longer exists."
                reasons.append((scenario["feature_id"], gone))
            elif link["state"] == "changed":
                what = (
                    f'changed from "{link["title"]}" to "{link["current_title"]}"'
                    if link["title"] != link["current_title"]
                    else "changed"
                )
                reasons.append((scenario["feature_id"], f"{scenario['code']} covers {link['code']}, which {what}."))
    return reasons


def _feature_rows(
    session: Session,
    project_id: int,
    scenario_set: ScenarioSet,
    scenarios: list,
    tagged: list[tuple[int | None, str]],
    feature_of: dict[str, int | None],
) -> list[dict[str, Any]]:
    """One row per feature: how many scenarios, its own status, and its own review reasons."""
    with_requirements = set(feature_of.values())
    rows = []
    for feature in features.list_features(session, project_id):
        count = sum(1 for s in scenarios if s["feature_id"] == feature.id)
        if not count and feature.id not in with_requirements:
            continue
        reasons = [reason for fid, reason in tagged if fid == feature.id]
        status = (
            PlanStatus.APPROVED.value if feature.id in scenario_set.approved_features and count
            else PlanStatus.DRAFT.value if count else "Not started"
        )  # fmt: skip
        rows.append({"feature_id": feature.id, "name": feature.name, "scenarios": count, "status": status,
                     "needs_review": bool(reasons), "review_reasons": reasons})  # fmt: skip
    return rows


def _row(details: dict[str, Any], feature_id: int | None) -> dict[str, Any]:
    """The whole set as one row (feature_id None), or one feature's row."""
    if feature_id is None:
        return {"status": details["status"].value, "needs_review": details["needs_review"],
                "review_reasons": details["review_reasons"], "scenarios": len(details["scenarios"])}  # fmt: skip
    found = [row for row in details["features"] if row["feature_id"] == feature_id]
    return found[0] if found else {"status": "Not started", "needs_review": False, "review_reasons": [], "scenarios": 0}


def _of(scenarios: list, feature_id: int | None) -> list:
    return [s for s in scenarios if feature_id in (None, s["feature_id"])]


def _sync_status(session: Session, scenario_set: ScenarioSet) -> None:
    """Approved when every feature that has scenarios is approved; otherwise Draft."""
    session.flush()
    needed = {s["feature_id"] for s in describe(session, scenario_set)["scenarios"]}
    done = bool(needed) and needed <= set(scenario_set.approved_features)
    if done and scenario_set.status != PlanStatus.APPROVED:
        scenario_set.status, scenario_set.approved_at = PlanStatus.APPROVED, utc_now()
    elif not done:
        scenario_set.status, scenario_set.approved_at = PlanStatus.DRAFT, None
    session.add(scenario_set)


def _scenario_feature(session: Session, project_id: int, scenario: Scenario) -> int | None:
    return _feature_of_codes(session, project_id, [link.requirement_code for link in _links(session, scenario.id)])


def _feature_of_codes(session: Session, project_id: int, codes: list[str]) -> int | None:
    """The feature of the first of these requirement codes, as a scenario's feature is decided."""
    feature_of = {r.code: r.feature_id for r in _requirements(session, project_id)}
    return feature_of.get(codes[0]) if codes else None


def _editable_set(session: Session, project_id: int, touched: set[int | None]) -> ScenarioSet:
    """Where an edit to these features goes: the current version, unless one of them is approved in it.

    Then a new draft copy is made, so an approved version is never changed. The copy keeps the approvals of the
    features the edit does not touch.
    """
    current = latest_set(session, project_id)
    if current.status == PlanStatus.DRAFT and not touched & set(current.approved_features):
        return current
    copy = ScenarioSet(
        project_id=project_id,
        version=current.version + 1,
        warnings=[],
        provider="manual",
        plan_id=current.plan_id,
        requirements_approved_at=current.requirements_approved_at,
        requirement_fingerprints=current.requirement_fingerprints,
        built_from=current.built_from,
        approved_features=[f for f in current.approved_features if f not in touched],
    )
    session.add(copy)
    session.flush()
    for scenario in _scenarios(session, current.id):
        links = _links(session, scenario.id)
        titles = {link.requirement_code: link.requirement_title for link in links}
        prints = {link.requirement_code: link.requirement_fingerprint for link in links}
        _add_scenario(session, copy.id, scenario.code, scenario.model_dump(), titles, prints)
    _sync_status(session, copy)
    return copy


def _add_scenario(
    session: Session, set_id: int, code: str, fields: dict[str, Any], titles: dict[str, str], prints: dict[str, str]
) -> None:
    """Add a scenario with a link per requirement. `prints` has each requirement's fingerprint (or "" if unknown)."""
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
                                        requirement_title=title,
                                        requirement_fingerprint=prints.get(requirement_code, "")))  # fmt: skip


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


def _latest_or_none(session: Session, project_id: int) -> ScenarioSet | None:
    try:
        return latest_set(session, project_id)
    except ScenarioSetNotFoundError:
        return None


def _highest_code(session: Session, project_id: int) -> int:
    """The highest TS number the project has ever used, in any version."""
    query = select(Scenario.code).join(ScenarioSet, Scenario.set_id == ScenarioSet.id)
    codes = session.exec(query.where(ScenarioSet.project_id == project_id)).all()
    return max((int(c.split("-")[1]) for c in codes if c.split("-")[-1].isdigit()), default=0)


def _next_version(session: Session, project_id: int) -> int:
    highest = session.exec(select(func.max(ScenarioSet.version)).where(ScenarioSet.project_id == project_id)).one()
    return (highest or 0) + 1
