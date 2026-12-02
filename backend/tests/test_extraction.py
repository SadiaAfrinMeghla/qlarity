"""Tests for text extraction."""

from io import BytesIO

from docx import Document
from pypdf import PdfWriter

from backend.app.models.requirement_file import FileStatus
from backend.app.services.extraction import extract_text


def make_pdf(text: str | None) -> bytes:
    """Build a small valid PDF. With text=None the page is blank, like a scanned page."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
    ]
    stream = b"" if text is None else f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref)
    return bytes(out)


def make_docx(paragraphs, table=None) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table:
        grid = document.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                grid.cell(r, c).text = value
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# ---- TXT ----

def test_txt_utf8():
    assert extract_text("TXT", b"CHK-01 As a shopper") == ("CHK-01 As a shopper", FileStatus.READY)


def test_txt_utf8_with_byte_order_mark_has_no_stray_character():
    text, status = extract_text("TXT", "﻿CHK-01".encode("utf-8"))
    assert (text, status) == ("CHK-01", FileStatus.READY)


def test_txt_bangla():
    text, _ = extract_text("TXT", "ক্রেতা কার্টে পণ্য যোগ করতে পারবে".encode("utf-8"))
    assert text == "ক্রেতা কার্টে পণ্য যোগ করতে পারবে"


def test_txt_utf16_from_notepad_is_decoded_correctly():
    text, status = extract_text("TXT", "CHK-01 As a shopper".encode("utf-16"))
    assert (text, status) == ("CHK-01 As a shopper", FileStatus.READY)


def test_txt_in_older_windows_encoding():
    text, status = extract_text("TXT", "Café requirement".encode("cp1252"))
    assert (text, status) == ("Café requirement", FileStatus.READY)


def test_txt_with_only_spaces_has_no_text():
    assert extract_text("TXT", b"  \n \r\n  ") == ("", FileStatus.NO_TEXT)


def test_text_is_tidied():
    text, _ = extract_text("TXT", b"line one  \r\n\r\n\r\n\r\nline two\r\n")
    assert text == "line one\n\nline two"


# ---- PDF ----

def test_pdf_with_text():
    text, status = extract_text("PDF", make_pdf("Shopper can add products"))
    assert status == FileStatus.READY
    assert "Shopper can add products" in text


def test_scanned_pdf_without_text_is_flagged():
    assert extract_text("PDF", make_pdf(None)) == ("", FileStatus.NO_TEXT)


def test_blank_page_pdf_from_pypdf_is_flagged():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)
    assert extract_text("PDF", buffer.getvalue()) == ("", FileStatus.NO_TEXT)


def test_password_protected_pdf_fails_cleanly():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    buffer = BytesIO()
    writer.write(buffer)
    assert extract_text("PDF", buffer.getvalue()) == ("", FileStatus.FAILED)


def test_corrupt_pdf_fails_cleanly():
    assert extract_text("PDF", b"%PDF-1.4 this is not really a pdf") == ("", FileStatus.FAILED)


# ---- DOCX ----

def test_docx_paragraphs():
    text, status = extract_text("DOCX", make_docx(["CHK-01 Add to cart", "CHK-02 Update quantity"]))
    assert status == FileStatus.READY
    assert text == "CHK-01 Add to cart\nCHK-02 Update quantity"


def test_docx_tables_are_included_in_order():
    data = make_docx(["Requirements"], table=[["ID", "Story"], ["CHK-01", "Add to cart"]])
    text, _ = extract_text("DOCX", data)
    assert text == "Requirements\nID | Story\nCHK-01 | Add to cart"


def test_two_cells_with_the_same_value_are_both_kept():
    data = make_docx([], table=[["ID", "Mandatory", "Testable"], ["CHK-03", "Yes", "Yes"]])
    text, _ = extract_text("DOCX", data)
    assert text == "ID | Mandatory | Testable\nCHK-03 | Yes | Yes"


def test_merged_cells_are_read_once():
    document = Document()
    grid = document.add_table(rows=1, cols=3)
    grid.cell(0, 0).text = "Merged title"
    grid.cell(0, 0).merge(grid.cell(0, 1))
    grid.cell(0, 2).text = "Other"
    buffer = BytesIO()
    document.save(buffer)
    text, _ = extract_text("DOCX", buffer.getvalue())
    assert text == "Merged title | Other"


def test_table_nested_inside_a_table_cell_is_read():
    document = Document()
    outer = document.add_table(rows=1, cols=1)
    inner = outer.cell(0, 0).add_table(rows=1, cols=2)
    inner.cell(0, 0).text = "CHK-09"
    inner.cell(0, 1).text = "Login with email"
    buffer = BytesIO()
    document.save(buffer)
    text, status = extract_text("DOCX", buffer.getvalue())
    assert status == FileStatus.READY
    assert "CHK-09 | Login with email" in text


def test_empty_docx_has_no_text():
    assert extract_text("DOCX", make_docx([])) == ("", FileStatus.NO_TEXT)


def test_zip_that_is_not_a_docx_fails_cleanly():
    import zipfile

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("hello.txt", "not a word document")
    assert extract_text("DOCX", buffer.getvalue()) == ("", FileStatus.FAILED)


def test_unknown_type_fails_cleanly():
    assert extract_text("XLSX", b"data") == ("", FileStatus.FAILED)
