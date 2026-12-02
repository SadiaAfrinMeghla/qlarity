"""Tests for the upload rules and file storage."""

import pytest

from backend.app.services import uploads

PDF = b"%PDF-1.7\nsome content"
DOCX = b"PK\x03\x04rest of a zip file"


@pytest.mark.parametrize(
    "filename, data, expected",
    [
        ("req.pdf", PDF, ("req.pdf", "PDF")),
        ("req.DOCX", DOCX, ("req.DOCX", "DOCX")),
        ("notes.txt", b"CHK-01 As a shopper...", ("notes.txt", "TXT")),
    ],
)
def test_valid_files_are_accepted(filename, data, expected):
    assert uploads.validate_upload(filename, data) == expected


def test_unsupported_type_is_rejected():
    with pytest.raises(uploads.UnsupportedFileTypeError, match="only PDF, DOCX and TXT"):
        uploads.validate_upload("sheet.xlsx", b"data")


def test_missing_filename_is_rejected():
    with pytest.raises(uploads.UnsupportedFileTypeError):
        uploads.validate_upload(None, b"data")


def test_empty_file_is_rejected():
    with pytest.raises(uploads.EmptyFileError, match="is empty"):
        uploads.validate_upload("req.txt", b"")


def test_file_over_the_limit_is_rejected(monkeypatch):
    monkeypatch.setattr(uploads, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(uploads.FileTooLargeError, match="over 20 MB"):
        uploads.validate_upload("req.txt", b"x" * 11)


def test_file_exactly_at_the_limit_is_accepted(monkeypatch):
    monkeypatch.setattr(uploads, "MAX_UPLOAD_BYTES", 10)
    assert uploads.validate_upload("req.txt", b"x" * 10) == ("req.txt", "TXT")


@pytest.mark.parametrize(
    "filename, data",
    [("fake.pdf", b"just text"), ("fake.docx", b"just text"), ("fake.txt", b"abc\x00def")],
)
def test_renamed_file_is_rejected(filename, data):
    with pytest.raises(uploads.FileContentMismatchError, match="does not look like a real"):
        uploads.validate_upload(filename, data)


@pytest.mark.parametrize(
    "raw, clean",
    [
        ("../../secret.txt", "secret.txt"),
        ("C:\\Users\\me\\req.pdf", "req.pdf"),
        ("folder/req.pdf", "req.pdf"),
        ("  req\x00.pdf  ", "req.pdf"),
    ],
)
def test_clean_filename_removes_folders_and_control_characters(raw, clean):
    assert uploads.clean_filename(raw) == clean


def test_save_and_delete_file(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path)
    stored = uploads.save_to_disk(7, b"hello", "TXT")
    assert stored.endswith(".txt")
    assert uploads.path_on_disk(7, stored).read_bytes() == b"hello"
    uploads.delete_from_disk(7, stored)
    assert not uploads.path_on_disk(7, stored).exists()
    uploads.delete_from_disk(7, stored)  # deleting twice must not fail


def test_two_uploads_of_the_same_name_get_different_stored_names(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path)
    assert uploads.save_to_disk(1, b"a", "PDF") != uploads.save_to_disk(1, b"a", "PDF")


def test_delete_project_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(uploads, "UPLOAD_DIR", tmp_path)
    uploads.save_to_disk(3, b"a", "TXT")
    uploads.delete_project_folder(3)
    assert not (tmp_path / "3").exists()
    uploads.delete_project_folder(3)  # missing folder must not fail


def test_utf16_text_file_is_accepted():
    """Notepad's 'Unicode' option saves UTF-16, which has zero bytes in normal text."""
    data = "CHK-01 As a shopper".encode("utf-16")  # includes the byte-order marker
    assert uploads.validate_upload("req.txt", data) == ("req.txt", "TXT")
