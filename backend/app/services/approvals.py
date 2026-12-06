"""Requirement approval, one feature at a time.

Each feature's requirements are approved on their own (features.requirements_approved_at). The project counts as
approved (projects.requirements_approved_at) only when every feature that has requirements is approved, so a QA can
finish Login while Payment is still being clarified. Any change clears the approval of the features it touches.
"""

from datetime import datetime

from sqlmodel import Session, select

from ..models.feature import Feature
from ..models.project import Project, utc_now
from ..models.requirement import Requirement


def clear(session: Session, project_id: int, feature_ids: set[int | None] | None = None) -> None:
    """Un-approve these features (all of them when None), and with them the project as a whole."""
    for feature in _features(session, project_id):
        if (feature_ids is None or feature.id in feature_ids) and feature.requirements_approved_at is not None:
            feature.requirements_approved_at = None
            session.add(feature)
    project = session.get(Project, project_id)
    if project.requirements_approved_at is not None:
        project.requirements_approved_at = None
        session.add(project)


def approve(session: Session, project_id: int, feature_ids: set[int]) -> None:
    """Approve these features, then approve the project if every feature with requirements is now approved."""
    now = utc_now()
    for feature in _features(session, project_id):
        if feature.id in feature_ids:
            feature.requirements_approved_at = now
            session.add(feature)
    session.flush()
    sync(session, project_id, now)


def sync(session: Session, project_id: int, now: datetime | None = None) -> None:
    """Set the project's approval from its features' approvals."""
    project = session.get(Project, project_id)
    needed = set(session.exec(select(Requirement.feature_id).where(Requirement.project_id == project_id)).all())
    approved = {f.id for f in _features(session, project_id) if f.requirements_approved_at is not None}
    if needed and needed <= approved:
        project.requirements_approved_at = project.requirements_approved_at or now or utc_now()
    else:
        project.requirements_approved_at = None
    session.add(project)


def is_approved(session: Session, project_id: int, feature_id: int | None) -> bool:
    """Is this feature's requirements approved? None asks about the whole project."""
    if feature_id is None:
        return session.get(Project, project_id).requirements_approved_at is not None
    feature = session.get(Feature, feature_id)
    return feature is not None and feature.requirements_approved_at is not None


def _features(session: Session, project_id: int) -> list[Feature]:
    return list(session.exec(select(Feature).where(Feature.project_id == project_id)).all())
