"""Business rules for requirement files: upload, list, read text, delete."""

from sqlmodel import Session, select

from ..models.requirement_file import RequirementFile
from . import features, uploads
from .extraction import extract_text
from .projects import get_project


class RequirementFileNotFoundError(Exception):
    pass


def list_files(session: Session, project_id: int) -> list[RequirementFile]:
    get_project(session, project_id)  # 404 if the project does not exist
    query = select(RequirementFile).where(RequirementFile.project_id == project_id)
    return list(session.exec(query.order_by(RequirementFile.created_at, RequirementFile.id)).all())


def get_file(session: Session, project_id: int, file_id: int) -> RequirementFile:
    get_project(session, project_id)
    file = session.get(RequirementFile, file_id)
    if file is None or file.project_id != project_id:  # never show another project's file
        raise RequirementFileNotFoundError(file_id)
    return file


def add_file(
    session: Session, project_id: int, filename: str | None, data: bytes, feature_ids: list[int] | None = None
) -> RequirementFile:
    """Check, read and store a file. A file with the same name in this project is replaced.

    feature_ids: the features the file covers. Left out, a replaced file keeps the old one's features and a new
    file goes into the project's default feature.
    """
    get_project(session, project_id)
    chosen = features.check_feature_ids(session, project_id, feature_ids or [])  # before anything is stored
    name, file_type = uploads.validate_upload(filename, data)
    text, status = extract_text(file_type, data)

    old = [f for f in list_files(session, project_id) if f.filename.casefold() == name.casefold()]
    stored_name = uploads.save_to_disk(project_id, data, file_type)
    file = RequirementFile(
        project_id=project_id,
        filename=name,
        file_type=file_type,
        size_bytes=len(data),
        stored_name=stored_name,
        extracted_text=text,
        status=status,
    )
    try:
        session.add(file)
        session.flush()  # gives the file its id
        # A replaced file keeps the features the old one covered; a new file goes into the project's default feature.
        covered = features.features_of_files(session, [f.id for f in old])
        features.link_file(session, file.id, chosen or covered or [features.default_feature(session, project_id).id])
        for previous in old:
            session.delete(previous)
        session.commit()
    except Exception:
        session.rollback()
        uploads.delete_from_disk(project_id, stored_name)  # no row, so no file either
        raise
    for previous in old:  # only remove the old files once the database agrees
        uploads.delete_from_disk(project_id, previous.stored_name)
    session.refresh(file)
    return file


def delete_file(session: Session, project_id: int, file_id: int) -> None:
    file = get_file(session, project_id, file_id)
    stored_name = file.stored_name
    session.delete(file)
    session.commit()
    uploads.delete_from_disk(project_id, stored_name)
