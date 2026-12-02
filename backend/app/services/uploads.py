"""Upload rules and file storage. No HTTP and no database in here."""

import re
import shutil
import uuid
from pathlib import Path, PureWindowsPath

from ..core.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_BYTES, UPLOAD_DIR


class UploadError(Exception):
    """The file cannot be accepted. str(error) is a message that is safe to show to the user."""


class UnsupportedFileTypeError(UploadError):
    pass


class FileTooLargeError(UploadError):
    pass


class EmptyFileError(UploadError):
    pass


class FileContentMismatchError(UploadError):
    pass


def clean_filename(name: str) -> str:
    """Keep only the file's own name: no folders, no control characters, at most 255 characters."""
    base = PureWindowsPath(name).name  # understands both / and \ separators
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return base[:255]


def _looks_like(ext: str, data: bytes) -> bool:
    """Check the content matches the extension, so a renamed file is caught."""
    if ext == "pdf":
        return b"%PDF-" in data[:1024]
    if ext == "docx":
        return data[:4] == b"PK\x03\x04"  # a .docx is a zip file
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # UTF-16 text (Notepad's "Unicode") has a marker first
        return True
    return b"\x00" not in data  # other text files never contain NUL bytes


def validate_upload(filename: str | None, data: bytes) -> tuple[str, str]:
    """Return (clean filename, file type such as 'PDF') or raise an UploadError."""
    name = clean_filename(filename or "")
    ext = Path(name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileTypeError(f"{name or 'This file'}: only PDF, DOCX and TXT files are supported.")
    if not data:
        raise EmptyFileError(f"{name} is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise FileTooLargeError(f"{name} is over 20 MB. Split it or paste the relevant sections.")
    if not _looks_like(ext, data):
        raise FileContentMismatchError(f"{name} does not look like a real {ext.upper()} file.")
    return name, ext.upper()


def save_to_disk(project_id: int, data: bytes, file_type: str) -> str:
    """Write the file under a unique name and return that name."""
    folder = UPLOAD_DIR / str(project_id)
    folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{file_type.lower()}"
    (folder / stored_name).write_bytes(data)
    return stored_name


def path_on_disk(project_id: int, stored_name: str) -> Path:
    return UPLOAD_DIR / str(project_id) / stored_name


def delete_from_disk(project_id: int, stored_name: str) -> None:
    path_on_disk(project_id, stored_name).unlink(missing_ok=True)


def delete_project_folder(project_id: int) -> None:
    shutil.rmtree(UPLOAD_DIR / str(project_id), ignore_errors=True)
