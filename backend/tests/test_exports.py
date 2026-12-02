"""Tests for exporting clarification questions. A fake provider stands in for the real AI."""

from io import BytesIO
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from backend.app.ai.fake import FakeProvider
from backend.app.services.exports import safe_filename

AI_ANSWER = {
    "objective": "Checkout",
    "summary": "Small",
    "functions": ["Cart"],
    "requirements": [
        {
            "key": "R1",
            "module": "Pay",
            "title": "Payment methods",
            "description": "",
            "type": "Functional",
            "status": "Needs clarification",
            "source": "",
            "quote": "",
        }
    ],
    "missing": [],
    "vague": [],
    "conflicts": [],
    "edge_cases": [],
    "questions": [
        {"requirement_key": "R1", "question": "Which cards?", "reason": "Not listed.", "suggested_answer": "Visa"},
        {"requirement_key": "", "question": "Which browsers?", "reason": "", "suggested_answer": ""},
    ],
}


@pytest.fixture
def project(client, monkeypatch):
    monkeypatch.setattr("backend.app.api.analysis.get_provider", lambda **kwargs: FakeProvider(answer=AI_ANSWER))
    pid = client.post("/api/projects", json={"name": "Apex Checkout"}).json()["id"]
    client.post(f"/api/projects/{pid}/analysis", json={"pasted_text": "Pay by card"})
    return pid


def test_excel_export(client, project):
    client.put(f"/api/projects/{project}/questions/Q-01/answer", json={"answer": "Visa and Mastercard"})
    response = client.get(f"/api/projects/{project}/questions/export.xlsx")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert 'filename="apex-checkout-clarifications.xlsx"' in response.headers["content-disposition"]

    sheet = load_workbook(BytesIO(response.content))["Clarifications"]
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0][:5] == ("Question ID", "Requirement", "Requirement title", "Module", "Question")
    assert rows[1][:9] == (
        "Q-01",
        "REQ-001",
        "Payment methods",
        "Pay",
        "Which cards?",
        "Not listed.",
        "Visa",
        "Visa and Mastercard",
        "Answered",
    )
    assert rows[2][:3] == ("Q-02", "—", "Whole document")
    assert sheet.freeze_panes == "A2"


def test_email_lists_only_open_questions(client, project):
    client.put(f"/api/projects/{project}/questions/Q-02/answer", json={"answer": "Chrome"})
    text = client.get(f"/api/projects/{project}/questions/export.txt").text
    assert text.startswith("Subject: Apex Checkout: 1 clarification question before testing")
    assert "1. [Q-01 · REQ-001 Payment methods] Which cards?" in text
    assert "Why we ask: Not listed." in text and "Suggested answer: Visa" in text
    assert "Which browsers?" not in text


def test_email_when_everything_is_answered(client, project):
    for code in ("Q-01", "Q-02"):
        client.put(f"/api/projects/{project}/questions/{code}/answer", json={"answer": "Yes"})
    assert (
        "all clarification questions are answered" in client.get(f"/api/projects/{project}/questions/export.txt").text
    )


def test_export_for_missing_project_is_404(client):
    assert client.get("/api/projects/999/questions/export.xlsx").status_code == 404
    assert client.get("/api/projects/999/questions/export.txt").status_code == 404


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Apex Checkout", "apex-checkout-x.xlsx"),
        ('a/b\\c:"d"', "a-b-c-d-x.xlsx"),
        ("ক্রেতা", "project-x.xlsx"),
    ],
)
def test_safe_filename(name, expected):
    assert safe_filename(name, "x.xlsx") == expected


def test_text_that_looks_like_a_formula_stays_text(client, project):
    """Formula injection: text from documents, the AI or a client must never run as an Excel formula."""
    attack = '=HYPERLINK("http://evil.example","Click")'
    client.put(f"/api/projects/{project}/questions/Q-01/answer", json={"answer": attack})
    content = client.get(f"/api/projects/{project}/questions/export.xlsx").content

    cell = load_workbook(BytesIO(content))["Clarifications"]["H2"]  # the Answer column
    assert cell.value == attack and cell.data_type == "s"
    with ZipFile(BytesIO(content)) as archive:
        sheet_xml = archive.read("xl/worksheets/sheet1.xml").decode()
    assert "<f>" not in sheet_xml  # no formula anywhere in the file
