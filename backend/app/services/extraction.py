"""Pull the text out of an uploaded file. No HTTP and no database in here."""

import re
from io import BytesIO

from docx import Document
from docx.table import Table
from pypdf import PdfReader

from ..models.requirement_file import FileStatus


def extract_text(file_type: str, data: bytes) -> tuple[str, FileStatus]:
    """Return (text, status). Never raises: a file we cannot read comes back as Failed."""
    try:
        if file_type == "TXT":
            text = _from_txt(data)
        elif file_type == "PDF":
            text = _from_pdf(data)
        elif file_type == "DOCX":
            text = _from_docx(data)
        else:
            return "", FileStatus.FAILED
    except Exception:  # a corrupt or unusual file must never crash the upload
        return "", FileStatus.FAILED

    text = _tidy(text)
    if not text:
        return "", FileStatus.NO_TEXT  # e.g. a scanned PDF that only contains images
    return text, FileStatus.READY


def _from_txt(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")  # also removes a UTF-8 byte-order mark
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")  # older Windows text files


def _from_pdf(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("password protected")
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _from_docx(data: bytes) -> str:
    document = Document(BytesIO(data))
    parts = []
    for item in document.iter_inner_content():  # paragraphs and tables, in page order
        if isinstance(item, Table):
            parts.extend(_table_rows(item))
        else:
            parts.append(item.text)
    return "\n".join(parts)


def _table_rows(table: Table) -> list[str]:
    rows = []
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if cell._tc in seen:  # a merged cell is returned once per column it spans
                continue
            seen.add(cell._tc)
            text = _cell_text(cell)
            if text:
                cells.append(text)
        if cells:
            rows.append(" | ".join(cells))
    return rows


def _cell_text(cell) -> str:
    """A cell's own paragraphs, plus any table nested inside it."""
    parts = []
    for item in cell.iter_inner_content():
        if isinstance(item, Table):
            parts.extend(_table_rows(item))
        else:
            parts.append(item.text)
    return "\n".join(part for part in parts if part.strip()).strip()


def _tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
