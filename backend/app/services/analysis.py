"""Requirement analysis: gather a project's text, run the agent, and keep the result."""

from typing import Any

from sqlmodel import Session, delete, select

from ..agents import requirement_analysis
from ..ai.base import AIProvider
from ..models.analysis import Analysis
from ..models.requirement import Question, QuestionStatus, Requirement, RequirementOrigin
from ..models.requirement_file import FileStatus, RequirementFile
from . import approvals, features, requirement_codes, templates
from .projects import get_project
from .requirement_files import list_files

# About 40,000 words. Keeps a call inside the free tier's limits and leaves room for the answer.
MAX_ANALYSIS_CHARS = 150_000


class AnalysisInputError(Exception):
    """The project has no usable text, or too much. str(error) is safe to show to the user."""


def build_input(files: list[RequirementFile], pasted_text: str = "") -> str:
    """Join the readable files and the pasted text, each under a heading the AI can cite as a source."""
    sections = [
        f"=== File: {f.filename} ===\n{f.extracted_text.strip()}"
        for f in files
        if f.status == FileStatus.READY and f.extracted_text.strip()
    ]
    if pasted_text.strip():
        sections.append(f"=== Pasted requirement text ===\n{pasted_text.strip()}")
    if not sections:
        raise AnalysisInputError(
            "There is no readable requirement text. Upload a readable file or paste the text first."
        )

    text = "\n\n".join(sections)
    if len(text) > MAX_ANALYSIS_CHARS:
        raise AnalysisInputError(
            f"The requirement text is too long to analyse at once ({len(text):,} characters; the limit is "
            f"{MAX_ANALYSIS_CHARS:,}). Remove some files, or split the work into smaller projects."
        )
    return text


class NoAnalysisError(Exception):
    """The project has not been analysed yet."""


def run_analysis(
    session: Session,
    project_id: int,
    provider: AIProvider,
    pasted_text: str = "",
    feature_ids: list[int] | None = None,
    template_id: int | None = None,
    notes: str = "",
) -> Analysis:
    """Gather the text, ask the agent, and save the result. Nothing is saved if any step fails.

    `feature_ids` limits the analysis to those features: only their files are read, and only their requirements
    are replaced or matched. Left empty, it covers the whole project. A template and notes give the AI extra
    guidance; both are optional and never change the rules the agent follows.
    """
    files = list_files(session, project_id)  # also checks that the project exists
    scope = _scope(session, project_id, feature_ids or [])
    template = templates.get_template(session, template_id, "analysis") if template_id else None
    in_scope = files if scope.whole else _files_in(session, files, scope.ids)
    try:
        text = build_input(in_scope, pasted_text)
    except AnalysisInputError:
        if scope.whole:
            raise
        raise AnalysisInputError(
            "There is no readable requirement text in the chosen features. Add a readable file to them, "
            "or paste the text first."
        ) from None
    result = requirement_analysis.analyze(
        provider, text, templates.guidance(template, notes)
    )  # slow: the AI call happens here

    project = get_project(session, project_id)
    old = _ai_requirements(session, project_id, None if scope.whole else scope.ids)
    # A scoped run can still return a requirement that lives in another feature (pasted text is always read, and
    # a file can cover several features). Matching it keeps one copy, with its code and its feature.
    outside = [] if scope.whole else _ai_requirements_outside(session, project_id, old)
    result, changes = requirement_codes.assign_codes(
        project, old, _other_codes(session, project_id, old), result, outside
    )
    returned = {r["id"] for r in result["requirements"]}
    came_back = [r for r in outside if r.code in returned]
    replaced = old + came_back
    keep_feature = {r.code: r.feature_id for r in came_back}
    result = _number_questions(result, _kept_question_numbers(session, project_id, replaced, scope.whole))
    analysis = Analysis(
        project_id=project_id,
        result=result,
        changes=changes,
        feature_ids=[] if scope.whole else scope.ids,
        notes=notes.strip(),
        template_name=template.name if template else "",
        provider=provider.name,
        model=getattr(provider, "model", ""),
    )
    session.add(analysis)
    by_source = _feature_of_source(session, files, scope)

    def feature_of(requirement: dict[str, Any]) -> int:
        return keep_feature.get(requirement["id"]) or by_source(requirement["source"])

    _replace_requirements_and_questions(session, project_id, result, replaced, scope.whole, feature_of)
    session.commit()  # the analysis, requirements and questions are saved together, or not at all
    session.refresh(analysis)
    return analysis


class _Scope:
    """The features an analysis covers. `whole` means every feature (the default)."""

    def __init__(self, ids: list[int], whole: bool, first: int):
        self.ids, self.whole, self.first = ids, whole, first  # `first`: where a requirement goes if unsure


def _scope(session: Session, project_id: int, feature_ids: list[int]) -> _Scope:
    features.default_feature(session, project_id)  # a project always has a feature
    ordered = [f.id for f in features.list_features(session, project_id)]  # by position
    chosen = features.check_feature_ids(session, project_id, feature_ids)  # raises FeatureNotFoundError
    ids = [i for i in ordered if i in chosen] if chosen else ordered
    return _Scope(ids, whole=set(ids) == set(ordered), first=ids[0])


def _files_in(session: Session, files: list[RequirementFile], feature_ids: list[int]) -> list[RequirementFile]:
    by_file = features.feature_ids_by_file(session, [f.id for f in files])
    return [f for f in files if set(by_file[f.id]) & set(feature_ids)]


def _feature_of_source(session: Session, files: list[RequirementFile], scope: _Scope):
    """A function from a requirement's source (a file name) to the feature it belongs to.

    A file can cover several features. The requirement goes to the first of them (by feature order) that the
    analysis covers. Pasted text, or a source the app cannot match, goes to the first feature covered.
    """
    by_file = features.feature_ids_by_file(session, [f.id for f in files])
    position = {fid: index for index, fid in enumerate(scope.ids)}
    by_name = {}
    for f in files:
        covered = sorted((i for i in by_file[f.id] if i in position), key=position.get)
        if covered:
            by_name.setdefault(f.filename, covered[0])

    def feature_of(source: str) -> int:
        return by_name.get(source, scope.first)

    return feature_of


def _replace_requirements_and_questions(
    session: Session,
    project_id: int,
    result: dict[str, Any],
    old: list[Requirement],
    whole: bool,
    feature_of,
) -> None:
    """Swap in the new analysis for its scope. Manual requirements, other features and matching answers are kept."""
    old_codes = {r.code for r in old}
    references = {r.code: r.external_ref for r in old}  # a person's Jira key stays with the requirement's code
    questions = session.exec(select(Question).where(Question.project_id == project_id)).all()
    replaced = [q for q in questions if whole or q.requirement_code in old_codes]
    old_answers = {_same(q.question): q for q in replaced if q.status == QuestionStatus.ANSWERED}
    # Delete first, straight away, so a kept code never clashes with its old row.
    for question in replaced:
        session.delete(question)
    if old:
        session.exec(delete(Requirement).where(Requirement.id.in_([r.id for r in old])))
    session.flush()

    for r in result["requirements"]:  # codes are final already (see requirement_codes.assign_codes)
        session.add(
            Requirement(
                project_id=project_id,
                code=r["id"],
                module=r["module"],
                title=r["title"],
                description=r["description"],
                type=r["type"],
                status=r["status"],
                source=r["source"],
                quote=r["quote"],
                origin=RequirementOrigin.AI,
                feature_id=feature_of(r),
                external_ref=references.get(r["id"], ""),
            )
        )

    for q in result["questions"]:
        previous = old_answers.get(_same(q["question"]))
        session.add(
            Question(
                project_id=project_id,
                code=q["id"],
                requirement_code=q["req"],
                question=q["question"],
                reason=q["reason"],
                suggested_answer=q["suggested_answer"],
                answer=previous.answer if previous else "",
                status=QuestionStatus.ANSWERED if previous else QuestionStatus.OPEN,
                answered_at=previous.answered_at if previous else None,
            )
        )

    # New requirements must be approved again: every feature after a whole analysis, else the features it touched.
    touched = {r.feature_id for r in old} | {feature_of(r) for r in result["requirements"]}
    approvals.clear(session, project_id, None if whole else touched)


def _kept_question_numbers(session: Session, project_id: int, old: list[Requirement], whole: bool) -> int:
    """The highest Q number among the questions this analysis leaves alone (0 when it replaces them all)."""
    if whole:
        return 0
    old_codes = {r.code for r in old}
    kept = [
        q.code for q in session.exec(select(Question).where(Question.project_id == project_id)).all()
        if q.requirement_code not in old_codes
    ]  # fmt: skip
    return max((int(c.split("-")[1]) for c in kept if c.startswith("Q-") and c[2:].isdigit()), default=0)


def _number_questions(result: dict[str, Any], after: int) -> dict[str, Any]:
    """Number the new questions Q-01, Q-02 ... after the ones that are kept, so codes never clash."""
    if not after:
        return result
    questions = [{**q, "id": f"Q-{after + index:02d}"} for index, q in enumerate(result["questions"], start=1)]
    return {**result, "questions": questions}


def _same(question: str) -> str:
    return " ".join(question.split()).casefold()


def _other_codes(session: Session, project_id: int, old: list[Requirement]) -> set[str]:
    """Codes this analysis must not use: every requirement it is not replacing (manual ones, other features)."""
    replaced = {r.id for r in old}
    query = select(Requirement).where(Requirement.project_id == project_id)
    return {r.code for r in session.exec(query).all() if r.id not in replaced}


def _ai_requirements(session: Session, project_id: int, feature_ids: list[int] | None) -> list[Requirement]:
    """The AI-made requirements an analysis replaces: all of them, or only those in the given features."""
    query = select(Requirement).where(Requirement.project_id == project_id, Requirement.origin == RequirementOrigin.AI)
    if feature_ids is not None:
        query = query.where(Requirement.feature_id.in_(feature_ids))
    return list(session.exec(query.order_by(Requirement.id)).all())


def _ai_requirements_outside(session: Session, project_id: int, old: list[Requirement]) -> list[Requirement]:
    """The AI-made requirements a scoped analysis does not cover: the ones in the other features."""
    covered = {r.id for r in old}
    return [r for r in _ai_requirements(session, project_id, None) if r.id not in covered]


def get_latest(session: Session, project_id: int) -> Analysis:
    get_project(session, project_id)
    query = (
        select(Analysis)
        .where(Analysis.project_id == project_id)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .limit(1)
    )
    analysis = session.exec(query).first()
    if analysis is None:
        raise NoAnalysisError(project_id)
    return analysis
