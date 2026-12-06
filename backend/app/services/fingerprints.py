"""Requirement fingerprints: how plans and scenarios know a requirement really changed.

A fingerprint is a short code made from what a requirement says: its module, title, description, type and the
answered clarification questions about it. Approving the requirements again does not change it; editing the
wording or answering a question differently does. Plans and scenario sets keep the fingerprints they were built
on, so "needs review" can name the exact requirements that changed, were removed or were added.
"""

import hashlib
import json

from sqlmodel import Session, select

from ..models.requirement import Question, QuestionStatus, Requirement


def _clean(text: str) -> str:
    return " ".join(text.split()).casefold()


def compute(requirement: Requirement, answers: list[tuple[str, str]]) -> str:
    """The fingerprint of one requirement. `answers` are its (question, answer) pairs."""
    parts = [
        _clean(requirement.module),
        _clean(requirement.title),
        _clean(requirement.description),
        _clean(requirement.type),
        sorted((_clean(question), _clean(answer)) for question, answer in answers),
    ]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def current(session: Session, project_id: int) -> dict[str, str]:
    """{requirement code: fingerprint} for every requirement the project has today."""
    answered: dict[str, list[tuple[str, str]]] = {}
    questions = session.exec(
        select(Question).where(Question.project_id == project_id, Question.status == QuestionStatus.ANSWERED)
    ).all()
    for question in questions:
        answered.setdefault(question.requirement_code, []).append((question.question, question.answer))
    requirements = session.exec(select(Requirement).where(Requirement.project_id == project_id)).all()
    return {r.code: compute(r, answered.get(r.code, [])) for r in requirements}


def reasons(saved: dict[str, str], now: dict[str, str], subject: str) -> list[str]:
    """Plain sentences naming what changed since `saved`.

    `subject` finishes the sentence, e.g. "the plan was made" gives "REQ-003 changed after the plan was made.".
    """
    changed = sorted(code for code in now if code in saved and saved[code] != now[code])
    removed = sorted(code for code in saved if code not in now)
    added = sorted(code for code in now if code not in saved)
    return (
        [f"{code} changed after {subject}." for code in changed]
        + [f"{code} was removed after {subject}." for code in removed]
        + [f"{code} was added after {subject}." for code in added]
    )
