"""Requirement analysis: gather a project's text, run the agent, and keep the result."""

from typing import Any

from sqlmodel import Session, delete, select

from ..agents import requirement_analysis
from ..ai.base import AIProvider
from ..models.analysis import Analysis
from ..models.project import Project
from ..models.requirement import Question, QuestionStatus, Requirement, RequirementOrigin
from ..models.requirement_file import FileStatus, RequirementFile
from . import features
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


def run_analysis(session: Session, project_id: int, provider: AIProvider, pasted_text: str = "") -> Analysis:
    """Gather the text, ask the agent, and save the result. Nothing is saved if any step fails."""
    files = list_files(session, project_id)  # also checks that the project exists
    text = build_input(files, pasted_text)
    result = requirement_analysis.analyze(provider, text)  # slow: the AI call happens here
    result = _skip_manual_codes(result, _manual_codes(session, project_id))
    analysis = Analysis(
        project_id=project_id,
        result=result,
        provider=provider.name,
        model=getattr(provider, "model", ""),
    )
    session.add(analysis)
    _replace_requirements_and_questions(session, project_id, result)
    session.commit()  # the analysis, requirements and questions are saved together, or not at all
    session.refresh(analysis)
    return analysis


def _replace_requirements_and_questions(session: Session, project_id: int, result: dict[str, Any]) -> None:
    """Swap in the new analysis. Manual requirements and matching answers are kept; approval is reset."""
    old_answers = {
        _same(q.question): q
        for q in session.exec(select(Question).where(Question.project_id == project_id)).all()
        if q.status == QuestionStatus.ANSWERED
    }
    # Delete first, straight away, so the new REQ-001 never clashes with the old one.
    session.exec(delete(Question).where(Question.project_id == project_id))
    session.exec(
        delete(Requirement).where(Requirement.project_id == project_id, Requirement.origin == RequirementOrigin.AI)
    )

    feature_id = features.default_feature(session, project_id).id  # chunk 15 lets the analysis assign features
    for r in result["requirements"]:  # codes already skip manual ones (see _skip_manual_codes)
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
                feature_id=feature_id,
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

    project = session.get(Project, project_id)
    project.requirements_approved_at = None  # new requirements must be approved again
    session.add(project)


def _same(question: str) -> str:
    return " ".join(question.split()).casefold()


def _manual_codes(session: Session, project_id: int) -> set[str]:
    query = select(Requirement.code).where(
        Requirement.project_id == project_id, Requirement.origin == RequirementOrigin.MANUAL
    )
    return set(session.exec(query).all())


def _skip_manual_codes(result: dict[str, Any], manual_codes: set[str]) -> dict[str, Any]:
    """Renumber the AI's requirements so they never use a manual requirement's code.

    A manual requirement keeps its code for life, so anything that refers to it (an answer, and later
    test cases and the RTM) stays correct. Every reference inside the result is updated to match.
    """
    if not manual_codes:
        return result
    new_codes: dict[str, str] = {}
    number = 0
    for requirement in result["requirements"]:
        number += 1
        while f"REQ-{number:03d}" in manual_codes:
            number += 1
        new_codes[requirement["id"]] = f"REQ-{number:03d}"

    def renamed(code: str) -> str:
        return new_codes.get(code, code)  # "—" (whole document) and unknown codes stay as they are

    updated = {**result, "requirements": [{**r, "id": renamed(r["id"])} for r in result["requirements"]]}
    for key in ("missing", "vague", "conflicts", "edge_cases", "questions"):
        updated[key] = [{**item, "req": renamed(item["req"])} for item in result[key]]
    return updated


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
