"""Import a team's existing test cases from Excel.

One sheet is one feature: it is matched to a feature of the same name, or a new feature is made for it. Each
column gets a role (guessed from its header, or taken from the project's format), which a person can change in
the preview. Nothing is saved until the person confirms the preview.

Imported cases come in as a new Draft version, so an approved version is never changed. They are not linked to a
scenario: they keep their own feature, never need review, and are kept when the AI makes test cases again. A
scenario column with codes that exist links the case; a requirement column fills its requirement codes (Qlarity
codes or Jira keys). Results come in through the status labels; an unknown label is "Not tested", with a warning.
The original ID is kept as an extra column, and the cases get new TC codes after the highest the project has used.
"""

import io
import re
from typing import Any

from openpyxl import load_workbook
from sqlmodel import Session, select

from ..models.feature import Feature
from ..models.project import utc_now
from ..models.requirement import Requirement
from ..models.scenario import Priority
from ..models.test_case import Automation, ExecutionStatus, TestCase, TestCaseSet
from . import features
from . import test_case_formats as formats
from . import test_cases as cases_service
from .projects import get_project

MAX_SHEETS = 30
MAX_ROWS = 2000  # cases in one import, every sheet together
SAMPLES = 3  # example rows shown per sheet in the preview
SKIP = "skip"  # a column that is not imported
ROLES = [*formats.ROLES, SKIP]
EXTRA = {"ai", "tester", "fixed", "feature", "id"}  # kept as an extra column on the case, by column name
FIELD_TEXT = 5000
NO_HEADER = "No header row found in the first 10 rows, so this sheet is skipped."


class ImportInvalidError(Exception):
    """The file or the plan cannot be used. str(error) is safe to show to the user."""


# ---- preview ----


def preview(session: Session, project_id: int, data: bytes) -> dict[str, Any]:
    """What an import of this file would do: per sheet its feature, row count and example rows, plus every
    column's role and every status label's meaning. Saves nothing and never calls the AI."""
    project = get_project(session, project_id)
    known = _known_roles(formats.for_project(session, project))
    existing = {f.name.casefold(): f for f in features.list_features(session, project_id)}
    columns: dict[str, str] = {}
    sheets, labels = [], {}
    for ws in _sheets(data):
        table = formats.sheet_table(ws)
        if table is None:
            sheets.append({"sheet": ws.title, "rows": 0, "columns": [], "feature_id": None, "new_feature": "",
                           "include": False, "samples": [],
                           "warnings": [NO_HEADER]})  # fmt: skip
            continue
        names, rows = table
        for name in names:
            columns.setdefault(name, known.get(name.casefold()) or formats.guess_role(name))
        roles = [columns[name] for name in names]
        if "status" in roles:
            for row in rows:
                label = row[roles.index("status")]
                if label:
                    labels.setdefault(label, _status(label))
        match = existing.get(ws.title.strip().casefold())
        has_title = "title" in roles
        if has_title:  # only rows with a title become test cases; blank and section rows are skipped
            rows = [row for row in rows if row[roles.index("title")]]
        sheets.append({
            "sheet": ws.title,
            "rows": len(rows),
            "columns": names,
            "feature_id": match.id if match else None,
            "new_feature": "" if match else ws.title.strip()[:80],
            "include": bool(rows) and has_title,
            "samples": [_sample(names, roles, row) for row in rows[:SAMPLES]],
            "warnings": [] if has_title else ["No column holds the test case title. Pick one below."],
        })  # fmt: skip
    return {
        "sheets": sheets,
        "columns": [{"name": name, "role": role} for name, role in columns.items()],
        "statuses": [{"label": label, "status": status} for label, status in labels.items()],
        "features": [{"id": f.id, "name": f.name} for f in features.list_features(session, project_id)],
        "roles": ROLES,
    }


# ---- import ----


def run(session: Session, project_id: int, data: bytes, plan: dict[str, Any]) -> tuple[TestCaseSet, dict[str, Any]]:
    """Import the sheets the plan includes, in one new Draft version. Returns (the set, a summary).

    plan: {"columns": {column name: role}, "sheets": [{"sheet", "include", "feature_id" or "new_feature",
    "replace"}]}. replace: the feature's earlier imported (not linked) cases are removed first.
    """
    project = get_project(session, project_id)
    roles = {**_known_roles(formats.for_project(session, project))}
    roles.update({str(k).casefold(): v for k, v in (plan.get("columns") or {}).items()})
    bad = sorted({r for r in roles.values() if r not in ROLES})
    if bad:
        raise ImportInvalidError(f"Unknown column role: {', '.join(bad)}.")
    chosen = [s for s in plan.get("sheets") or [] if s.get("include")]
    if not chosen:
        raise ImportInvalidError("Pick at least one sheet to import.")
    books = {ws.title: ws for ws in _sheets(data)}

    # read and check everything before anything is saved
    lookups = _lookups(session, project_id)
    work, warnings, total = [], [], 0
    for item in chosen:
        name = item.get("sheet")
        if name not in books:
            raise ImportInvalidError(f'The file has no sheet named "{name}".')
        table = formats.sheet_table(books[name])
        if table is None:
            raise ImportInvalidError(f'Sheet "{name}" has no header row.')
        names, rows = table
        sheet_roles = [roles.get(n.casefold(), formats.guess_role(n)) for n in names]
        if "title" not in sheet_roles:
            raise ImportInvalidError(f'Sheet "{name}": pick the column that holds the test case title.')
        doubled = sorted({r for r in sheet_roles if r in formats.SINGLE_ROLES and sheet_roles.count(r) > 1})
        if doubled:
            raise ImportInvalidError(f'Sheet "{name}": only one column can be {", ".join(doubled)}.')
        made = [_case(names, sheet_roles, row, lookups) for row in rows]
        kept = [m for m in made if m is not None]
        total += len(kept)
        if total > MAX_ROWS:
            raise ImportInvalidError(f"At most {MAX_ROWS} test cases can be imported at once. Split the file.")
        work.append((item, name, kept, len(made) - len(kept)))
        warnings += [f'Sheet "{name}": {w}' for w in _row_warnings(kept)]
    targets = [_target(session, project_id, item) for item, *_ in work]
    for found, (item, *_) in zip(targets, work, strict=True):
        if isinstance(found, str) and not found:
            raise ImportInvalidError(f'Sheet "{item.get("sheet")}": pick a feature or name a new one.')

    # save: new features first, then one new version holding everything
    feature_ids, made = [], {}
    for found in targets:
        if isinstance(found, str) and found.casefold() not in made:  # two sheets may name the same new feature
            feature = Feature(project_id=project_id, name=found, position=_next_position(session, project_id))
            session.add(feature)
            session.flush()
            made[found.casefold()] = feature.id
        feature_ids.append(made[found.casefold()] if isinstance(found, str) else found)
    previous = cases_service._latest_or_none(session, project_id)
    replaced = {fid for fid, (item, *_) in zip(feature_ids, work, strict=True) if item.get("replace")}
    touched = set(feature_ids)
    case_set = TestCaseSet(
        project_id=project_id,
        version=cases_service._next_version(session, project_id),
        warnings=warnings[:50],
        provider="import",
        scenario_set_id=previous.scenario_set_id if previous else None,
        built_from=previous.built_from if previous else [],
        scenario_prints=cases_service._saved_prints(session, previous) if previous else {},
        approved_features=[f for f in previous.approved_features if f not in touched] if previous else [],
    )
    session.add(case_set)
    session.flush()
    removed = 0
    if previous is not None:
        for case in cases_service._cases(session, previous.id):
            if not case.scenario_code and case.feature_id in replaced:
                removed += 1
                continue
            session.add(TestCase(**case.model_dump(exclude={"id", "set_id"}), set_id=case_set.id))
    number = cases_service._highest_code(session, project_id)
    sheets = []
    for fid, (_item, name, kept, skipped) in zip(feature_ids, work, strict=True):
        for fields in kept:
            number += 1
            session.add(TestCase(set_id=case_set.id, code=f"TC-{number:03d}", feature_id=fid, **fields))
        sheets.append({"sheet": name, "feature_id": fid, "imported": len(kept), "skipped": skipped})
    cases_service._sync_status(session, case_set)
    session.commit()
    session.refresh(case_set)
    summary = {
        "imported": sum(s["imported"] for s in sheets),
        "skipped": sum(s["skipped"] for s in sheets),
        "replaced": removed,
        "sheets": sheets,
        "warnings": warnings,
    }
    return case_set, summary


# ---- helpers ----


def _sheets(data: bytes) -> list:
    try:
        book = load_workbook(io.BytesIO(data), data_only=True)  # data_only: a formula's last value, e.g. its ID
    except Exception:  # openpyxl raises many kinds for a file that is not a real .xlsx
        raise ImportInvalidError(
            "This is not an Excel (.xlsx) file Qlarity can read. Save it as .xlsx and try again."
        ) from None
    return book.worksheets[:MAX_SHEETS]


def _known_roles(fmt: dict[str, Any]) -> dict[str, str]:
    """{column name: role} from the project's own format; the industry standard only fills in what is guessed."""
    return {c["name"].casefold(): c["role"] for c in fmt["columns"]} if fmt.get("id") is not None else {}


def _target(session: Session, project_id: int, item: dict[str, Any]) -> int | str:
    """The sheet's feature id, or the name of a new feature (an existing name is used, never made twice)."""
    if item.get("feature_id"):
        features.check_feature_ids(session, project_id, [int(item["feature_id"])])  # raises FeatureNotFoundError
        return int(item["feature_id"])
    name = " ".join(str(item.get("new_feature") or "").split())[:80]
    same = [f for f in features.list_features(session, project_id) if f.name.casefold() == name.casefold()]
    return same[0].id if name and same else name


def _next_position(session: Session, project_id: int) -> int:
    return max((f.position for f in features.list_features(session, project_id)), default=-1) + 1


def _lookups(session: Session, project_id: int) -> dict[str, Any]:
    """Codes a row may name: requirements (by code or Jira key) and today's scenarios."""
    requirements = session.exec(select(Requirement).where(Requirement.project_id == project_id)).all()
    by_code = {r.code.upper(): r.code for r in requirements}
    by_code.update({r.external_ref.upper(): r.code for r in requirements if r.external_ref})
    scenario_set = cases_service._latest_scenario_set(session, project_id)
    return {"requirements": by_code, "scenarios": cases_service._scenario_snapshots(session, scenario_set)}


def _case(names: list[str], roles: list[str], row: list[str], lookups: dict[str, Any]) -> dict[str, Any] | None:
    """One row as a test case's fields, or None when it has no title (a blank or section row)."""
    value = {role: row[i] for i, role in enumerate(roles) if role not in EXTRA and role != SKIP}
    title = value.get("title", "")
    if not title:
        return None
    extra = {names[i]: row[i] for i, role in enumerate(roles) if role in EXTRA and row[i]}
    found: dict[str, Any] = {
        "title": title[:300],
        "steps": value.get("steps", "")[:FIELD_TEXT],
        "expected_result": value.get("expected", "")[:FIELD_TEXT],
        "preconditions": value.get("preconditions", "")[:FIELD_TEXT],
        "test_data": value.get("test_data", "")[:FIELD_TEXT],
        "priority": _priority(value.get("priority", "")),
        "automation": _automation(value.get("automation", "")),
        "actual_result": value.get("actual", "")[:FIELD_TEXT],
        "bug_ticket": value.get("bug", "")[:200],
        "comment": value.get("comment", "")[:FIELD_TEXT],
        "scenario_code": "",
        "scenario_title": "",
        "requirement_codes": [],
    }
    status = _status(value.get("status", ""))
    found["execution_status"] = ExecutionStatus(status or ExecutionStatus.NOT_TESTED.value)
    found["executed_at"] = utc_now() if found["execution_status"] != ExecutionStatus.NOT_TESTED else None
    notes = []
    if value.get("status") and status is None:
        notes.append(("status", value["status"]))
    if value.get("priority") and _priority(value["priority"]) == Priority.MEDIUM and not _is_medium(value["priority"]):
        notes.append(("priority", value["priority"]))
    codes = [c for c in re.split(r"[\s,;]+", value.get("requirement", "").upper()) if c]
    known = [lookups["requirements"][c] for c in codes if c in lookups["requirements"]]
    found["requirement_codes"] = list(dict.fromkeys(known))
    if len(known) < len(codes):
        notes.append(("requirement", value["requirement"]))
        extra.setdefault(_name_of(names, roles, "requirement"), value["requirement"])
    scenario = value.get("scenario", "").strip().upper()
    if scenario in lookups["scenarios"]:
        snapshot = lookups["scenarios"][scenario]
        found.update(scenario_code=scenario, scenario_title=snapshot["title"],
                     requirement_codes=snapshot["requirement_codes"])  # fmt: skip
    elif scenario:
        notes.append(("scenario", value["scenario"]))
        extra.setdefault(_name_of(names, roles, "scenario"), value["scenario"])
    found["fields"] = cases_service.clean_fields(extra)
    found["_notes"] = notes
    return found


def _row_warnings(kept: list[dict[str, Any]]) -> list[str]:
    """Plain sentences for what could not be read as it was, one per kind. Removes the notes from the rows."""
    seen: dict[str, list[str]] = {}
    for fields in kept:
        for kind, text in fields.pop("_notes"):
            seen.setdefault(kind, [])
            if text not in seen[kind]:
                seen[kind].append(text)
    words = {
        "status": "unknown status {} saved as Not tested",
        "priority": "unknown priority {} saved as Medium",
        "requirement": "requirement codes not in this project ({}) kept as text",
        "scenario": "scenario codes not in this project ({}) kept as text; the cases are not linked",
    }
    return [words[kind].format(", ".join(f'"{t[:40]}"' for t in texts[:5])) for kind, texts in seen.items()]


def _name_of(names: list[str], roles: list[str], role: str) -> str:
    return names[roles.index(role)]


def _status(label: str) -> str | None:
    """Qlarity's status for a team's label ("Pass" -> "Passed"), or None when it is unknown. Empty is Not tested."""
    text = label.strip()
    if not text:
        return ExecutionStatus.NOT_TESTED.value
    exact = {s.value.casefold(): s.value for s in ExecutionStatus}
    if text.casefold() in exact:
        return exact[text.casefold()]
    return formats.status_map({"columns": [{"role": "status", "values": [text]}]}).get(text)


def _priority(text: str) -> Priority:
    low = text.strip().lower()
    if low in {"high", "critical", "blocker", "highest", "urgent", "p0", "p1", "1"}:
        return Priority.HIGH
    if low in {"low", "minor", "trivial", "lowest", "p3", "p4", "3", "4"}:
        return Priority.LOW
    return Priority.MEDIUM


def _is_medium(text: str) -> bool:
    return text.strip().lower() in {"medium", "normal", "major", "moderate", "p2", "2"}


def _automation(text: str) -> Automation:
    low = text.strip().lower()
    if low in {"yes", "y", "true", "automated", "done"}:
        return Automation.YES
    if "candidate" in low or "planned" in low or "to be" in low:
        return Automation.CANDIDATE
    return Automation.NO


def _sample(names: list[str], roles: list[str], row: list[str]) -> dict[str, str]:
    """An example row for the preview: its title and status, if the sheet has them, else the first values."""
    pick = {role: row[i] for i, role in enumerate(roles)}
    return {"title": pick.get("title", "")[:160] or next((v for v in row if v), "")[:160],
            "status": pick.get("status", "")[:40]}  # fmt: skip
