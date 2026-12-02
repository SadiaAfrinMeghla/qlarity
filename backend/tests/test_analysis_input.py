"""Tests for gathering the text that the Requirement Analysis Agent reads."""

import pytest

from backend.app.models.requirement_file import FileStatus, RequirementFile
from backend.app.services import analysis


def file(name, text, status=FileStatus.READY):
    return RequirementFile(
        project_id=1,
        filename=name,
        file_type="TXT",
        size_bytes=len(text),
        stored_name="x.txt",
        extracted_text=text,
        status=status,
    )


def test_files_and_pasted_text_are_joined_under_headings():
    text = analysis.build_input(
        [file("brd.pdf", "CHK-01 Add to cart"), file("stories.txt", "CHK-02 Coupon")], "CHK-03 Pay"
    )
    assert text == (
        "=== File: brd.pdf ===\nCHK-01 Add to cart\n\n"
        "=== File: stories.txt ===\nCHK-02 Coupon\n\n"
        "=== Pasted requirement text ===\nCHK-03 Pay"
    )


def test_unreadable_files_are_skipped():
    files = [
        file("scan.pdf", "", FileStatus.NO_TEXT),
        file("broken.pdf", "", FileStatus.FAILED),
        file("ok.txt", "Login"),
    ]
    assert analysis.build_input(files) == "=== File: ok.txt ===\nLogin"


def test_pasted_text_alone_is_enough():
    assert analysis.build_input([], "  Login with email  ") == "=== Pasted requirement text ===\nLogin with email"


@pytest.mark.parametrize("files, pasted", [([], ""), ([], "   "), ([file("scan.pdf", "", FileStatus.NO_TEXT)], "")])
def test_no_readable_text_is_an_error(files, pasted):
    with pytest.raises(analysis.AnalysisInputError, match="no readable requirement text"):
        analysis.build_input(files, pasted)


def test_too_much_text_is_an_error(monkeypatch):
    monkeypatch.setattr(analysis, "MAX_ANALYSIS_CHARS", 50)
    with pytest.raises(analysis.AnalysisInputError, match="too long to analyse"):
        analysis.build_input([file("big.txt", "x" * 100)])


def test_text_exactly_at_the_limit_is_allowed(monkeypatch):
    text = analysis.build_input([file("a.txt", "abc")])
    monkeypatch.setattr(analysis, "MAX_ANALYSIS_CHARS", len(text))
    assert analysis.build_input([file("a.txt", "abc")]) == text
