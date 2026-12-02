"""Clarification questions in formats people can send: an Excel workbook and an email-ready text."""

import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models.project import Project
from ..models.requirement import Question, QuestionStatus, Requirement

COLUMNS = [  # (header, width)
    ("Question ID", 12),
    ("Requirement", 13),
    ("Requirement title", 30),
    ("Module", 16),
    ("Question", 50),
    ("Why we ask", 40),
    ("Suggested answer", 35),
    ("Answer", 45),
    ("Status", 12),
    ("Answered on", 14),
]


def safe_filename(project_name: str, suffix: str) -> str:
    """A file name that is safe on every system, e.g. 'apex-checkout-clarifications.xlsx'."""
    slug = re.sub(r"[^a-z0-9]+", "-", project_name.casefold()).strip("-")[:60] or "project"
    return f"{slug}-{suffix}"


def questions_workbook(project: Project, questions: list[Question], requirements: list[Requirement]) -> bytes:
    """One row per question, ready to send to a business analyst or client to fill in the Answer column."""
    titles = {r.code: r.title for r in requirements}
    modules = {r.code: r.module for r in requirements}
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Clarifications"

    sheet.append([header for header, _ in COLUMNS])
    for column, (_, width) in enumerate(COLUMNS, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
        cell = sheet.cell(row=1, column=column)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for q in questions:
        sheet.append(
            [
                q.code,
                q.requirement_code,
                titles.get(q.requirement_code, "Whole document"),
                modules.get(q.requirement_code, ""),
                q.question,
                q.reason,
                q.suggested_answer,
                q.answer,
                q.status.value,
                q.answered_at.date().isoformat() if q.answered_at else "",
            ]
        )
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"  # document text must never become a live formula (formula injection)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    sheet.freeze_panes = "A2"  # the header stays visible while scrolling
    sheet.auto_filter.ref = sheet.dimensions
    workbook.properties.title = f"{project.name}: clarification questions"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def questions_email(project: Project, questions: list[Question], requirements: list[Requirement]) -> str:
    """A plain-text email listing the open questions, ready to paste into Outlook or Gmail."""
    titles = {r.code: r.title for r in requirements}
    open_questions = [q for q in questions if q.status == QuestionStatus.OPEN]
    count = len(open_questions)
    if not count:
        return f"Subject: {project.name}: all clarification questions are answered\n\nThere are no open questions."

    lines = [
        f"Subject: {project.name}: {count} clarification question{'s' if count != 1 else ''} before testing",
        "",
        "Hello,",
        "",
        f"While preparing the test plan for {project.name}, we found {count} point{'s' if count != 1 else ''} "
        "in the requirements that need your confirmation. A suggested answer is included where we have one; "
        "please confirm it or reply with the correct rule.",
        "",
    ]
    for number, q in enumerate(open_questions, start=1):
        about = f"{q.requirement_code} {titles[q.requirement_code]}" if q.requirement_code in titles else "General"
        lines.append(f"{number}. [{q.code} · {about}] {q.question}")
        if q.reason:
            lines.append(f"   Why we ask: {q.reason}")
        if q.suggested_answer:
            lines.append(f"   Suggested answer: {q.suggested_answer}")
        lines.append("")
    lines += ["Thank you,", ""]
    return "\n".join(lines)
