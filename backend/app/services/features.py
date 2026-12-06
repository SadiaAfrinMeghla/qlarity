"""Features of a project. Chunk 13 step 1: every project has a default feature that new data goes into."""

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models.feature import DEFAULT_FEATURE, Feature, FileFeature
from ..models.requirement import Requirement
from ..models.requirement_file import RequirementFile


class FeatureNotFoundError(Exception):
    pass


class FeatureNameTakenError(Exception):
    pass


class LastFeatureError(Exception):
    """A project always keeps at least one feature."""


class FeatureOrderError(Exception):
    """The list sent for reordering is not exactly the project's features."""


def default_feature(session: Session, project_id: int) -> Feature:
    """The project's first feature, created as "General" if the project has none yet (flushed, not committed)."""
    query = select(Feature).where(Feature.project_id == project_id).order_by(Feature.position, Feature.id)
    feature = session.exec(query.limit(1)).first()
    if feature is None:
        feature = Feature(project_id=project_id, name=DEFAULT_FEATURE)
        session.add(feature)
        session.flush()
    return feature


def features_of_files(session: Session, file_ids: list[int]) -> list[int]:
    """The ids of every feature linked to any of these files, without repeats, in id order."""
    if not file_ids:
        return []
    query = select(FileFeature.feature_id).where(FileFeature.file_id.in_(file_ids)).distinct()
    return sorted(session.exec(query).all())


def link_file(session: Session, file_id: int, feature_ids: list[int]) -> None:
    for feature_id in dict.fromkeys(feature_ids):
        session.add(FileFeature(file_id=file_id, feature_id=feature_id))


# ---- the features API ----


def _require_project(session: Session, project_id: int) -> None:
    from .projects import get_project  # imported here because projects.py imports this module

    get_project(session, project_id)  # 404 if the project does not exist


def list_features(session: Session, project_id: int) -> list[Feature]:
    _require_project(session, project_id)
    query = select(Feature).where(Feature.project_id == project_id).order_by(Feature.position, Feature.id)
    return list(session.exec(query).all())


def get_feature(session: Session, project_id: int, feature_id: int) -> Feature:
    _require_project(session, project_id)
    feature = session.get(Feature, feature_id)
    if feature is None or feature.project_id != project_id:  # never show another project's feature
        raise FeatureNotFoundError(feature_id)
    return feature


def counts(session: Session, features: list[Feature]) -> dict[int, tuple[int, int]]:
    """feature id -> (files, requirements)."""
    ids = [f.id for f in features]
    if not ids:
        return {}
    files = dict(
        session.exec(
            select(FileFeature.feature_id, func.count())
            .where(FileFeature.feature_id.in_(ids))
            .group_by(FileFeature.feature_id)
        ).all()
    )
    reqs = dict(
        session.exec(
            select(Requirement.feature_id, func.count())
            .where(Requirement.feature_id.in_(ids))
            .group_by(Requirement.feature_id)
        ).all()
    )
    return {i: (files.get(i, 0), reqs.get(i, 0)) for i in ids}


def _name_taken(session: Session, project_id: int, name: str, except_id: int | None = None) -> bool:
    for f in list_features(session, project_id):
        if f.id != except_id and f.name.casefold() == name.casefold():
            return True
    return False


def _commit_or_name_taken(session: Session, name: str) -> None:
    try:
        session.commit()
    except IntegrityError:  # two saves at once: the database's unique rule fired
        session.rollback()
        raise FeatureNameTakenError(name) from None


def add_feature(session: Session, project_id: int, name: str) -> Feature:
    existing = list_features(session, project_id)
    if _name_taken(session, project_id, name):
        raise FeatureNameTakenError(name)
    feature = Feature(project_id=project_id, name=name, position=max((f.position for f in existing), default=-1) + 1)
    session.add(feature)
    _commit_or_name_taken(session, name)
    session.refresh(feature)
    return feature


def rename_feature(session: Session, project_id: int, feature_id: int, name: str) -> Feature:
    feature = get_feature(session, project_id, feature_id)
    if _name_taken(session, project_id, name, except_id=feature.id):
        raise FeatureNameTakenError(name)
    feature.name = name
    session.add(feature)
    _commit_or_name_taken(session, name)
    session.refresh(feature)
    return feature


def reorder_features(session: Session, project_id: int, ids: list[int]) -> list[Feature]:
    current = list_features(session, project_id)
    if sorted(ids) != sorted(f.id for f in current):  # also catches repeats, missing and foreign ids
        raise FeatureOrderError("Send every feature of the project exactly once.")
    by_id = {f.id: f for f in current}
    for position, feature_id in enumerate(ids):
        by_id[feature_id].position = position
        session.add(by_id[feature_id])
    session.commit()
    return list_features(session, project_id)


def delete_feature(session: Session, project_id: int, feature_id: int) -> Feature:
    """Delete a feature. Nothing is lost: its requirements and files move to the project's first remaining feature.

    Returns the feature they moved to.
    """
    feature = get_feature(session, project_id, feature_id)
    remaining = [f for f in list_features(session, project_id) if f.id != feature.id]
    if not remaining:
        raise LastFeatureError(feature_id)
    target = remaining[0]
    moved = session.exec(select(Requirement).where(Requirement.feature_id == feature.id)).all()
    for req in moved:
        req.feature_id = target.id
        session.add(req)
    if moved and feature.requirements_approved_at is None:  # unapproved requirements join the target feature
        target.requirements_approved_at = None
        session.add(target)
    file_ids = session.exec(select(FileFeature.file_id).where(FileFeature.feature_id == feature.id)).all()
    already = set(files_linked_to(session, file_ids, target.id))
    for file_id in file_ids:  # a file never ends up with no feature
        if file_id not in already:
            session.add(FileFeature(file_id=file_id, feature_id=target.id))
    session.flush()
    session.delete(feature)  # the database removes the old links
    session.commit()
    return target


def files_linked_to(session: Session, file_ids: list[int], feature_id: int) -> list[int]:
    """Which of these files are already linked to this feature."""
    if not file_ids:
        return []
    query = select(FileFeature.file_id).where(FileFeature.feature_id == feature_id, FileFeature.file_id.in_(file_ids))
    return list(session.exec(query).all())


# ---- the features of one file ----


def check_feature_ids(session: Session, project_id: int, feature_ids: list[int]) -> list[int]:
    """The ids without repeats; every one must belong to this project."""
    unique = list(dict.fromkeys(feature_ids))
    if unique:
        found = session.exec(select(Feature.id).where(Feature.project_id == project_id, Feature.id.in_(unique))).all()
        if len(found) != len(unique):
            raise FeatureNotFoundError(unique)
    return unique


def feature_ids_by_file(session: Session, file_ids: list[int]) -> dict[int, list[int]]:
    if not file_ids:
        return {}
    rows = session.exec(
        select(FileFeature.file_id, FileFeature.feature_id)
        .where(FileFeature.file_id.in_(file_ids))
        .order_by(FileFeature.file_id, FileFeature.feature_id)
    ).all()
    result: dict[int, list[int]] = {i: [] for i in file_ids}
    for file_id, feature_id in rows:
        result[file_id].append(feature_id)
    return result


def set_file_features(session: Session, project_id: int, file: RequirementFile, feature_ids: list[int]) -> list[int]:
    """Replace the features a file covers. A file must cover at least one."""
    ids = check_feature_ids(session, project_id, feature_ids)
    if not ids:
        raise FeatureNotFoundError([])
    for link in session.exec(select(FileFeature).where(FileFeature.file_id == file.id)).all():
        session.delete(link)
    session.flush()
    link_file(session, file.id, ids)
    session.commit()
    return ids
