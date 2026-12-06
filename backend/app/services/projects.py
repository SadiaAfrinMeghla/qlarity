"""Business rules for projects. Routes call these; they never touch HTTP."""

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models.project import Project, utc_now
from ..models.test_case_format import TestCaseFormat
from ..schemas.project import ProjectCreate, ProjectUpdate
from . import features, uploads


class ProjectNotFoundError(Exception):
    """No project has this id."""


class ProjectNameTakenError(Exception):
    """Another project already uses this name (case-insensitive)."""


class FormatNotFoundError(Exception):
    """No test case format has this id."""


def list_projects(session: Session) -> list[Project]:
    return list(session.exec(select(Project).order_by(Project.id)))


def get_project(session: Session, project_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise ProjectNotFoundError(project_id)
    return project


def _check_name_free(session: Session, name: str, exclude_id: int | None = None) -> None:
    # Compare in Python with casefold(): SQLite's lower() only folds A-Z, so "Ärger" and "ärger"
    # would both be allowed. casefold() also handles cases like "Straße" == "STRASSE".
    key = name.casefold()
    for other_id, other_name in session.exec(select(Project.id, Project.name)):
        if other_id != exclude_id and other_name.casefold() == key:
            raise ProjectNameTakenError(name)


def create_project(session: Session, data: ProjectCreate) -> Project:
    _check_name_free(session, data.name)
    project = Project(**data.model_dump())
    session.add(project)
    _commit_or_name_taken(session, data.name)
    features.default_feature(session, project.id)  # every project starts with the "General" feature
    session.commit()
    session.refresh(project)
    return project


def _commit_or_name_taken(session: Session, name: str) -> None:
    """Commit; if the database's unique rule on name fires (two saves at once), report it as a 409, not a 500."""
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ProjectNameTakenError(name) from None  # the database error is translated on purpose


def update_project(session: Session, project_id: int, data: ProjectUpdate) -> Project:
    project = get_project(session, project_id)
    changes = data.model_dump(exclude_unset=True)
    # Keep only fields whose value really differs, so an edit that changes nothing
    # (e.g. {} or re-saving the form as-is) does not move updated_at.
    changes = {k: v for k, v in changes.items() if v is not None or k in ("start_date", "test_case_format_id")}
    changes = {k: v for k, v in changes.items() if getattr(project, k) != v}
    if not changes:
        return project
    if (
        changes.get("test_case_format_id") is not None
        and session.get(TestCaseFormat, changes["test_case_format_id"]) is None
    ):
        raise FormatNotFoundError(changes["test_case_format_id"])
    if "name" in changes:
        _check_name_free(session, changes["name"], exclude_id=project_id)
    for field, value in changes.items():
        setattr(project, field, value)
    project.updated_at = utc_now()
    session.add(project)
    _commit_or_name_taken(session, project.name)
    session.refresh(project)
    return project


def delete_project(session: Session, project_id: int) -> None:
    project = get_project(session, project_id)
    session.delete(project)
    session.commit()
    uploads.delete_project_folder(project_id)  # the rows are removed by the database cascade
