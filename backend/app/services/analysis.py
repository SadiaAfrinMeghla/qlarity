"""Requirement analysis: gather a project's text, run the agent, and keep the result."""

from sqlmodel import Session, select

from ..agents import requirement_analysis
from ..ai.base import AIProvider
from ..models.analysis import Analysis
from ..models.requirement_file import FileStatus, RequirementFile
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
        raise AnalysisInputError("There is no readable requirement text. Upload a readable file or paste the text first.")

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
    analysis = Analysis(
        project_id=project_id, result=result, provider=provider.name, model=getattr(provider, "model", ""),
    )
    session.add(analysis)
    session.commit()
    session.refresh(analysis)
    return analysis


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
