"""Test case formats: read the team's Excel sheet, keep formats, and give each project its format.

Reading a sheet never calls the AI. It finds the header row, each column's role (from its header text), grouping
columns (merged cells such as "Module / Pages"), dropdown values (data validation), the ID style (e.g. TC-001,
also from a formula like ="TC-" & TEXT(ROW(A1), "000")), a few example rows and the header's look. A person checks
and corrects all of it before saving.
"""

import io
import re
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from ..models.project import Project, utc_now
from ..models.test_case import ExecutionStatus
from ..models.test_case_format import TestCaseFormat

# Who fills each role, and where its value is kept on a test case.
ROLES: dict[str, tuple[str, str]] = {
    "id": ("app", "the test case ID"),
    "feature": ("app", "the feature name"),
    "requirement": ("app", "the requirement codes it covers"),
    "scenario": ("app", "the scenario code it tests"),
    "title": ("ai", "title"),
    "steps": ("ai", "steps"),
    "expected": ("ai", "expected_result"),
    "preconditions": ("ai", "preconditions"),
    "test_data": ("ai", "test_data"),
    "priority": ("ai", "priority"),
    "automation": ("ai", "automation"),
    "ai": ("ai", "an extra column the AI fills"),
    "actual": ("tester", "actual_result"),
    "status": ("tester", "execution_status"),
    "bug": ("tester", "bug_ticket"),
    "comment": ("tester", "comment"),
    "tester": ("tester", "an extra column the tester fills"),
    "fixed": ("app", "the same value on every row"),
}
SINGLE_ROLES = set(ROLES) - {"ai", "tester", "fixed"}  # at most one column each
NEEDED_ROLES = ("title", "steps", "expected")  # a format without these cannot hold a test case
MAX_COLUMNS = 30
MAX_VALUES = 30
MAX_EXAMPLE_TEXT = 600


def _col(name: str, role: str, values: list[str] | None = None, width: float = 18.0) -> dict[str, Any]:
    return {"name": name, "role": role, "values": values or [], "value": "", "group": False, "width": width}


# The industry-standard layout, used by any project that has not picked its own format.
DEFAULT: dict[str, Any] = {
    "id": None,
    "name": "Industry standard",
    "columns": [
        _col("Test Case ID", "id", width=14),
        _col("Requirement ID", "requirement", width=16),
        _col("Scenario ID", "scenario", width=12),
        _col("Title", "title", width=40),
        _col("Preconditions", "preconditions", width=30),
        _col("Test Data", "test_data", width=30),
        _col("Steps", "steps", width=45),
        _col("Expected Result", "expected", width=40),
        _col("Priority", "priority", ["High", "Medium", "Low"], width=10),
        _col("Automation", "automation", ["Yes", "No", "Candidate"], width=12),
        _col("Actual Result", "actual", width=30),
        _col("Status", "status", [s.value for s in ExecutionStatus], width=14),
        _col("Bug ID", "bug", width=14),
        _col("Comments", "comment", width=25),
    ],
    "id_prefix": "TC-",
    "id_digits": 3,
    "numbering": "project",
    "examples": [],
    "style": {},
    "source": "",
}


class FormatNotFoundError(Exception):
    pass


class FormatNameTakenError(Exception):
    pass


class FormatInvalidError(Exception):
    """The format or the file cannot be used. str(error) is safe to show to the user."""


# ---- reading an Excel sheet ----


def guess_role(header: str) -> str:
    """A column's role from its header text. Anything unknown is an extra column the AI fills."""
    h = " ".join(re.sub(r"[^a-z0-9#/ ]", " ", header.lower()).split())
    words = set(re.split(r"[ /]", h))
    if words & {"bug", "bugs", "defect", "defects", "jira", "ticket", "tickets"}:
        return "bug"
    if words & {"id", "#"} or h in {"#", "no", "sl", "sl no", "s no", "sn", "serial"}:
        if words & {"req", "requirement", "requirements", "story", "stories"}:
            return "requirement"
        if "scenario" in words:
            return "scenario"
        return "id"
    if words & {"req", "requirement", "requirements", "story", "stories"}:
        return "requirement"
    if "step" in h:
        return "steps"
    if "expected" in words:
        return "expected"
    if "actual" in words:
        return "actual"
    if "status" in words or h in {"result", "pass fail", "pass/fail"}:
        return "status"
    if "precondition" in h.replace(" ", "").replace("-", ""):
        return "preconditions"
    if "test data" in h or h == "data":
        return "test_data"
    if "priority" in words:
        return "priority"
    if "automat" in h:
        return "automation"
    if words & {"remark", "remarks", "comment", "comments", "note", "notes"}:
        return "comment"
    if words & {"executed", "tester", "date", "build"} or "tested by" in h:
        return "tester"
    if "feature" in words:
        return "feature"
    if "test case" in h or "testcase" in h or words & {"title", "summary", "objective"} or h == "description":
        return "title"
    return "ai"


def read_excel(data: bytes, filename: str, sheet: str | None = None) -> dict[str, Any]:
    """A format worked out from one sheet of an Excel file, plus the file's sheet names. Not saved."""
    try:
        book = load_workbook(io.BytesIO(data))
    except Exception:  # openpyxl raises many kinds for a file that is not a real .xlsx
        raise FormatInvalidError(
            "This is not an Excel (.xlsx) file Qlarity can read. Save it as .xlsx and try again."
        ) from None
    names = book.sheetnames
    if sheet is not None and sheet not in names:
        raise FormatInvalidError(f'The file has no sheet named "{sheet}".')
    ws = book[sheet or names[0]]

    header_row = _header_row(ws)
    if header_row is None:
        raise FormatInvalidError(
            "No header row was found in the first 10 rows. The sheet needs a row of column names, "
            'such as "Test ID", "Steps" and "Expected Result".'
        )
    merged = _merged_values(ws)
    validations = _validations(ws)
    columns, letters = [], []
    for cell in ws[header_row]:
        name = str(cell.value or "").strip()
        if not name:
            continue
        letter = get_column_letter(cell.column)
        width = ws.column_dimensions[letter].width if letter in ws.column_dimensions else None
        column = _col(name[:80], guess_role(name), width=round(width or 18.0, 1))
        column["values"] = validations.get(letter, [])
        column["group"] = _is_group(ws, cell.column, header_row, merged)
        columns.append(column)
        letters.append(cell.column)
    _fix_duplicates(columns)

    rows = _data_rows(ws, header_row, letters, merged)
    for column, position in zip(columns, range(len(columns)), strict=True):
        if column["role"] == "status" and not column["values"]:
            seen = list(dict.fromkeys(r[position] for r in rows if r[position]))
            column["values"] = seen[:MAX_VALUES] if len(seen) <= MAX_VALUES else []
    prefix, digits = _id_style(ws, header_row, columns, letters)
    return {
        "sheets": names,
        "sheet": ws.title,
        "format": {
            "id": None,
            "name": Path(filename).stem[:80] or "Imported format",
            "columns": columns,
            "id_prefix": prefix,
            "id_digits": digits,
            "numbering": "per_feature",  # one sheet per feature is the usual layout; a person can change it
            "examples": _examples(columns, rows),
            "style": _style(ws, header_row),
            "source": f"{Path(filename).name} / {ws.title}"[:200],
        },
        "rows": len(rows),
    }


def sheet_table(ws) -> tuple[list[str], list[list[str]]] | None:
    """(column names, rows of text) of one sheet, merged cells filled in; None when it has no header row."""
    header_row = _header_row(ws)
    if header_row is None:
        return None
    names, letters = [], []
    for cell in ws[header_row]:
        name = str(cell.value or "").strip()
        if name:
            names.append(name[:80])
            letters.append(cell.column)
    return names, _data_rows(ws, header_row, letters, _merged_values(ws))


def _header_row(ws) -> int | None:
    """The first row (of the first 10) that looks most like column names: the most known roles."""
    best, best_score = None, 0
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 10)):
        texts = [str(c.value).strip() for c in row if isinstance(c.value, str) and c.value.strip()]
        if len(texts) < 2:
            continue
        score = sum(1 for t in texts if guess_role(t) != "ai")
        if score > best_score:
            best, best_score = row[0].row, score
    return best if best_score >= 2 else None


def _merged_values(ws) -> dict[tuple[int, int], Any]:
    """{(row, column): value} for every cell inside a merged range, taken from the range's top-left cell."""
    found = {}
    for cells in ws.merged_cells.ranges:
        value = ws.cell(cells.min_row, cells.min_col).value
        for r in range(cells.min_row, cells.max_row + 1):
            for c in range(cells.min_col, cells.max_col + 1):
                found[(r, c)] = value
    return found


def _is_group(ws, column: int, header_row: int, merged: dict) -> bool:
    """A grouping column: below the header, some of its cells are merged over several rows."""
    return any(
        cells.min_col <= column <= cells.max_col and cells.min_row > header_row and cells.max_row > cells.min_row
        for cells in ws.merged_cells.ranges
    )


def _validations(ws) -> dict[str, list[str]]:
    """{column letter: allowed values} from list-type data validation ("Pass,Fail,On Hold")."""
    found: dict[str, list[str]] = {}
    for rule in ws.data_validations.dataValidation:
        if rule.type != "list" or not rule.formula1 or not rule.formula1.startswith('"'):
            continue  # a list that points at other cells is not read
        values = [v.strip() for v in rule.formula1.strip('"').split(",") if v.strip()][:MAX_VALUES]
        for cells in str(rule.sqref).split():
            letter = re.match(r"[A-Z]+", cells)
            if letter and values:
                found.setdefault(letter.group(0), [v[:60] for v in values])
    return found


def _data_rows(ws, header_row: int, letters: list[int], merged: dict) -> list[list[str]]:
    rows = []
    for r in range(header_row + 1, ws.max_row + 1):
        values = []
        for c in letters:
            value = merged.get((r, c), ws.cell(r, c).value)
            values.append("" if value is None or str(value).startswith("=") else str(value).strip())
        if any(values):
            rows.append(values)
    return rows


def _id_style(ws, header_row: int, columns: list[dict], letters: list[int]) -> tuple[str, int]:
    """The ID's prefix and number of digits: from a formula such as ="TC-" & TEXT(ROW(A1), "000"), or a value."""
    position = next((i for i, c in enumerate(columns) if c["role"] == "id"), None)
    if position is None:
        return "TC-", 3
    for r in range(header_row + 1, min(ws.max_row, header_row + 20) + 1):
        value = ws.cell(r, letters[position]).value
        if value is None:
            continue
        text = str(value).strip()
        formula = re.match(r'^="([^"]{0,10})"\s*&\s*TEXT\(\s*ROW\([^)]*\)\s*,\s*"(0+)"\s*\)$', text, re.IGNORECASE)
        if formula:
            return formula.group(1), len(formula.group(2))
        plain = re.match(r"^(\D{0,10}?)(\d{1,6})$", text)
        if plain:
            return plain.group(1), len(plain.group(2))
    return "TC-", 3


def _examples(columns: list[dict], rows: list[list[str]]) -> list[dict[str, str]]:
    """Up to 3 well-filled rows, with only the columns the AI writes, so it can copy the team's style."""
    roles = [c["role"] for c in columns]
    needed = [roles.index(r) for r in NEEDED_ROLES if r in roles]
    written = [i for i, c in enumerate(columns) if ROLES[c["role"]][0] == "ai"]
    found, seen = [], set()
    for row in rows:
        if len(needed) < len(NEEDED_ROLES) or not all(row[i] for i in needed):
            continue
        key = row[needed[0]].casefold()
        if key in seen:
            continue
        seen.add(key)
        found.append({columns[i]["name"]: row[i][:MAX_EXAMPLE_TEXT] for i in written if row[i]})
        if len(found) == 3:
            break
    return found


def _style(ws, header_row: int) -> dict[str, Any]:
    cell = next((c for c in ws[header_row] if c.value), ws.cell(header_row, 1))
    title = next(
        (str(c.value).strip() for r in range(1, header_row) for c in ws[r] if c.value and str(c.value).strip()), ""
    )
    fill = cell.fill.fgColor.rgb if cell.fill and cell.fill.fill_type == "solid" else None
    color = cell.font.color.rgb if cell.font and cell.font.color else None
    return {
        "title": title[:200],
        "header_fill": fill if isinstance(fill, str) else "",
        "header_font_color": color if isinstance(color, str) else "",
        "font": cell.font.name or "" if cell.font else "",
        "header_bold": bool(cell.font and cell.font.b),
    }


def _fix_duplicates(columns: list[dict]) -> None:
    """Keep one column per single role: a second "Status" column becomes a tester column."""
    used: set[str] = set()
    for column in columns:
        if column["role"] in SINGLE_ROLES:
            if column["role"] in used:
                column["role"] = "tester" if ROLES[column["role"]][0] == "tester" else "ai"
            used.add(column["role"])


# ---- keeping formats ----


def list_formats(session: Session) -> list[TestCaseFormat]:
    return list(session.exec(select(TestCaseFormat).order_by(TestCaseFormat.name, TestCaseFormat.id)).all())


def get_format(session: Session, format_id: int) -> TestCaseFormat:
    found = session.get(TestCaseFormat, format_id)
    if found is None:
        raise FormatNotFoundError(format_id)
    return found


def create_format(session: Session, data: dict[str, Any]) -> TestCaseFormat:
    clean = validate(data)
    _check_name(session, clean["name"])
    found = TestCaseFormat(**clean)
    session.add(found)
    _commit(session, clean["name"])
    session.refresh(found)
    return found


def update_format(session: Session, format_id: int, data: dict[str, Any]) -> TestCaseFormat:
    found = get_format(session, format_id)
    clean = validate({**found.model_dump(), **data})
    _check_name(session, clean["name"], format_id)
    for key, value in clean.items():
        setattr(found, key, value)
    found.updated_at = utc_now()
    session.add(found)
    _commit(session, clean["name"])
    session.refresh(found)
    return found


def delete_format(session: Session, format_id: int) -> None:
    session.delete(get_format(session, format_id))  # projects using it go back to the default (SET NULL)
    session.commit()


def for_project(session: Session, project: Project) -> dict[str, Any]:
    """The format a project uses: its own, or the default."""
    if project.test_case_format_id is not None:
        found = session.get(TestCaseFormat, project.test_case_format_id)
        if found is not None:
            return found.model_dump()
    return DEFAULT


def validate(data: dict[str, Any]) -> dict[str, Any]:
    """A clean copy of a format, or FormatInvalidError saying what is wrong."""
    name = str(data.get("name") or "").strip()
    if not name or len(name) > 80:
        raise FormatInvalidError("Give the format a name of 1 to 80 characters.")
    raw = data.get("columns") or []
    if not 1 <= len(raw) <= MAX_COLUMNS:
        raise FormatInvalidError(f"A format has 1 to {MAX_COLUMNS} columns.")
    columns, names, roles = [], set(), []
    for item in raw:
        column_name = str(item.get("name") or "").strip()[:80]
        role = item.get("role")
        if not column_name:
            raise FormatInvalidError("Every column needs a name.")
        if column_name.casefold() in names:
            raise FormatInvalidError(f'Two columns are named "{column_name}". Column names must differ.')
        if role not in ROLES:
            raise FormatInvalidError(f'"{column_name}" has an unknown role.')
        names.add(column_name.casefold())
        roles.append(role)
        values = list(dict.fromkeys(str(v).strip()[:60] for v in item.get("values") or [] if str(v).strip()))
        columns.append({
            "name": column_name,
            "role": role,
            "values": values[:MAX_VALUES],
            "value": str(item.get("value") or "").strip()[:200] if role == "fixed" else "",
            "group": bool(item.get("group")) and role in {"ai", "feature", "fixed"},
            "width": min(max(float(item.get("width") or 18), 4), 120),
        })  # fmt: skip
    for role in SINGLE_ROLES:
        if roles.count(role) > 1:
            raise FormatInvalidError(f'Only one column can be "{role}".')
    missing = [role for role in NEEDED_ROLES if role not in roles]
    if missing:
        raise FormatInvalidError(
            "A test case needs a title, steps and an expected result. Pick a column for: " + ", ".join(missing) + "."
        )
    prefix = str(data.get("id_prefix") if data.get("id_prefix") is not None else "TC-")
    digits = int(data.get("id_digits") or 3)
    if len(prefix) > 10 or not 1 <= digits <= 6:
        raise FormatInvalidError("The ID prefix is at most 10 characters, with 1 to 6 digits.")
    numbering = data.get("numbering") or "per_feature"
    if numbering not in ("per_feature", "project"):
        raise FormatInvalidError('Numbering is "per_feature" or "project".')
    examples = [
        {k: str(v)[:MAX_EXAMPLE_TEXT] for k, v in row.items() if k.casefold() in names}
        for row in (data.get("examples") or [])[:3]
        if isinstance(row, dict)
    ]
    return {
        "name": name,
        "columns": columns,
        "id_prefix": prefix,
        "id_digits": digits,
        "numbering": numbering,
        "examples": [row for row in examples if row],
        "style": _clean_style(data.get("style")),
        "source": str(data.get("source") or "")[:200],
    }


def _clean_style(style: Any) -> dict[str, Any]:
    """Only the known look settings: a title, colours as hex (AARRGGBB or RRGGBB), a font name and bold."""
    if not isinstance(style, dict):
        return {}
    found: dict[str, Any] = {"title": str(style.get("title") or "")[:200]}
    for key in ("header_fill", "header_font_color"):
        value = str(style.get(key) or "")
        found[key] = value.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8}", value) else ""
    found["font"] = str(style.get("font") or "")[:40]
    found["header_bold"] = bool(style.get("header_bold"))
    return found


# ---- using a format ----


def status_map(fmt: dict[str, Any]) -> dict[str, str]:
    """{the team's status label: Qlarity's status}, e.g. "On Hold" -> "Blocked". Unknown labels are left out."""
    column = next((c for c in fmt["columns"] if c["role"] == "status"), None)
    found = {}
    for label in column["values"] if column else []:
        low = label.lower()
        if "partial" in low:
            status = ExecutionStatus.PARTIAL_PASSED
        elif "pass" in low and ("note" in low or "remark" in low):
            status = ExecutionStatus.PASSED_WITH_NOTES
        elif "pass" in low or low in {"ok", "done", "working"}:
            status = ExecutionStatus.PASSED
        elif "fail" in low or "not working" in low:
            status = ExecutionStatus.FAILED
        elif "block" in low or "hold" in low:
            status = ExecutionStatus.BLOCKED
        elif "not" in low and ("test" in low or "run" in low or "executed" in low) or low in {"pending", "to do"}:
            status = ExecutionStatus.NOT_TESTED
        else:
            continue
        found[label] = status.value
    return found


def extra_columns(fmt: dict[str, Any]) -> list[dict[str, Any]]:
    """The columns the AI fills that are not built in (e.g. "Module / Pages"), with their allowed values."""
    return [
        {"name": c["name"], "values": c["values"], "group": c["group"]} for c in fmt["columns"] if c["role"] == "ai"
    ]


def display_ids(fmt: dict[str, Any], cases: list[dict[str, Any]]) -> list[str]:
    """The ID each case shows in this format: numbered per feature (one sheet each), or across the project."""
    prefix, digits = fmt["id_prefix"], fmt["id_digits"]
    if fmt["numbering"] == "project":
        return [f"{prefix}{_number(c['code']):0{digits}d}" for c in cases]
    counters: dict[Any, int] = {}
    found = []
    for case in cases:
        counters[case.get("feature_id")] = counters.get(case.get("feature_id"), 0) + 1
        found.append(f"{prefix}{counters[case.get('feature_id')]:0{digits}d}")
    return found


def _number(code: str) -> int:
    """The number in a code: 12 for "TC-012"."""
    digits = re.sub(r"\D", "", code or "")
    return int(digits) if digits else 0


def _check_name(session: Session, name: str, except_id: int | None = None) -> None:
    if any(f.id != except_id and f.name.casefold() == name.casefold() for f in list_formats(session)):
        raise FormatNameTakenError(name)


def _commit(session: Session, name: str) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise FormatNameTakenError(name) from None
