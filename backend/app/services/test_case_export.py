"""Test cases as an Excel workbook laid out in the project's format.

With per-feature numbering each feature gets its own sheet and its IDs start again at TC-001, the way teams keep
one tab per module. The columns, their order and widths, the title banner, the header's colours and font, merged
grouping cells (such as "Module / Pages") and dropdowns (such as Status) all follow the format.
"""

import re
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from sqlmodel import Session, select

from ..models.feature import Feature
from ..models.project import Project
from . import test_case_formats as formats
from . import test_cases as service
from .exports import safe_filename

DEFAULT_FILL = "1F3A5F"
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def export(session: Session, project_id: int) -> tuple[bytes, str]:
    """The latest test cases as .xlsx bytes, with a file name. Raises TestCaseSetNotFoundError when there are none."""
    case_set = service.latest_set(session, project_id)
    project = session.get(Project, project_id)
    details = service.describe(session, case_set)
    fmt = details["format"]
    names = {f.id: f.name for f in session.exec(select(Feature).where(Feature.project_id == project_id))}
    order = [
        f.id for f in session.exec(select(Feature).where(Feature.project_id == project_id).order_by(Feature.position))
    ]
    cases = details["test_cases"]
    if fmt["numbering"] == "per_feature":
        sheets = [(names[f], [c for c in cases if c["feature_id"] == f]) for f in order]
        sheets = [(name, rows) for name, rows in sheets if rows]
        orphans = [c for c in cases if c["feature_id"] not in names]
        if orphans:
            sheets.append(("No feature", orphans))
    else:
        sheets = [("Test Cases", cases)]

    workbook = Workbook()
    workbook.remove(workbook.active)
    used: set[str] = set()
    for name, rows in sheets or [("Test Cases", [])]:
        _sheet(workbook.create_sheet(_sheet_name(name, used)), project, name, fmt, rows, names)
    workbook.properties.title = f"{project.name}: test cases v{case_set.version}"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), safe_filename(project.name, f"test-cases-v{case_set.version}.xlsx")


def _sheet(ws, project: Project, name: str, fmt: dict[str, Any], rows: list[dict], names: dict) -> None:
    columns, style = fmt["columns"], fmt.get("style") or {}
    font_name = style.get("font") or None
    first = 1
    if style.get("title"):  # the team's sheets have a title banner above the header
        title = name if name == "Test Cases" else f"{name} Test Cases"
        ws.cell(1, 1, f"{project.name} - {title}").font = Font(name=font_name, bold=True, size=14)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(columns))
        ws.cell(1, 1).alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24
        first = 2
    fill = _rgb(style.get("header_fill")) or DEFAULT_FILL
    color = _rgb(style.get("header_font_color")) or "FFFFFF"
    for number, column in enumerate(columns, start=1):
        cell = ws.cell(first, number, column["name"])
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.font = Font(name=font_name, bold=style.get("header_bold", True), color=color)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BOX
        ws.column_dimensions[get_column_letter(number)].width = column.get("width") or 18

    labels = _labels(fmt)
    for offset, case in enumerate(rows, start=1):
        for number, column in enumerate(columns, start=1):
            cell = ws.cell(first + offset, number, _value(column, case, labels, names))
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"  # test case text must never become a live formula (formula injection)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.font = Font(name=font_name)
            cell.border = BOX
    last = first + len(rows)
    for number, column in enumerate(columns, start=1):
        if column["group"]:
            _merge_runs(ws, number, first + 1, last)
        _dropdown(ws, number, column["values"], first + 1, max(last, first + 1))
    ws.freeze_panes = ws.cell(first + 1, 1)


def _value(column: dict, case: dict, labels: dict[str, str], names: dict) -> str:
    role = column["role"]
    status = case["execution_status"]
    status = status.value if hasattr(status, "value") else status
    simple = {
        "id": case["display_id"] or case["code"],
        "feature": names.get(case["feature_id"], ""),
        "requirement": ", ".join(case["requirement_codes"]),
        "scenario": case["scenario"]["code"],
        "title": case["title"],
        "steps": case["steps"],
        "expected": case["expected_result"],
        "preconditions": case["preconditions"],
        "test_data": case["test_data"],
        "priority": getattr(case["priority"], "value", case["priority"]),
        "automation": getattr(case["automation"], "value", case["automation"]),
        "actual": case["actual_result"],
        "status": labels.get(status, status if not labels else ""),
        "bug": case["bug_ticket"],
        "comment": case["comment"],
        "fixed": column.get("value", ""),
    }
    if role in simple:
        return simple[role]
    return (case.get("fields") or {}).get(column["name"], "")


def _labels(fmt: dict[str, Any]) -> dict[str, str]:
    """{Qlarity status: the team's label}, the first label for each status. Not tested stays blank if unmapped."""
    found: dict[str, str] = {}
    for label, status in formats.status_map(fmt).items():
        found.setdefault(status, label)
    return found


def _merge_runs(ws, column: int, start: int, end: int) -> None:
    """Merge each run of equal, non-empty values in a grouping column, like the team's own sheets."""
    row = start
    while row <= end:
        value, last = ws.cell(row, column).value, row
        while last + 1 <= end and value and ws.cell(last + 1, column).value == value:
            last += 1
        if last > row:
            ws.merge_cells(start_row=row, start_column=column, end_row=last, end_column=column)
            ws.cell(row, column).alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
        row = last + 1


def _dropdown(ws, column: int, values: list[str], start: int, end: int) -> None:
    """A list dropdown over the column's rows. Excel limits the list to 255 characters, without commas or quotes."""
    if not values or any("," in v or '"' in v for v in values):
        return
    formula = '"' + ",".join(values) + '"'
    if len(formula) > 255:
        return
    rule = DataValidation(type="list", formula1=formula, allow_blank=True)
    letter = get_column_letter(column)
    rule.add(f"{letter}{start}:{letter}{max(end, start + 200)}")  # room for rows the tester adds
    ws.add_data_validation(rule)


def _sheet_name(name: str, used: set[str]) -> str:
    """Excel sheet names: at most 31 characters, none of []:*?/\\, and unique (case-insensitive)."""
    base = re.sub(r"[\[\]:*?/\\]", "-", name).strip("' ")[:31] or "Sheet"
    found, number = base, 2
    while found.casefold() in used:
        suffix = f" ({number})"
        found, number = base[: 31 - len(suffix)] + suffix, number + 1
    used.add(found.casefold())
    return found


def _rgb(value: Any) -> str:
    """'FF1C4587' or '1C4587' -> '1C4587'; anything else -> ''."""
    text = str(value or "")
    return text[-6:].upper() if re.fullmatch(r"[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8}", text) else ""
