"""Importing a team's existing test cases from Excel: preview, then a new Draft version of unlinked cases."""

import io
import json

from openpyxl import Workbook

from . import test_test_cases_api as cases_api

ai, project, url = cases_api.ai, cases_api.project, cases_api.url  # the same fixtures: a fake AI, a ready project

HEADER = ["Test ID", "Module / Pages", "Test Cases", "Steps To Reproduce", "Expected Result", "Actual Result",
          "Status", "Remarks"]  # fmt: skip


def workbook(sheets: dict[str, list[list[str]]], header=HEADER) -> bytes:
    """An Excel file like a team's: a title row, the header, then one row per case; merged module cells."""
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        ws = book.create_sheet(name)
        ws.append([f"{name} test cases"])
        ws.append(header)
        for row in rows:
            ws.append(row)
        if len(rows) > 1 and header is HEADER:
            ws.merge_cells(start_row=3, start_column=2, end_row=2 + len(rows), end_column=2)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


LOGIN = [
    ["TC_01", "Sign in", "Valid user signs in", "1. Open\n2. Sign in", "Home page", "Home page", "Pass", ""],
    ["TC_02", None, "Wrong password is refused", "1. Wrong password", "An error", "No error", "Fail", "BUG-9"],
    ["", None, "", "", "", "", "", ""],  # a blank row is skipped
    ["TC_03", None, "Locked user", "1. Sign in", "Locked message", "", "Maybe", ""],
]
PAYMENT = [["P-1", "Cart", "Pay by card", "1. Pay", "Paid", "", "On Hold", ""]]
FILE = workbook({"Login": LOGIN, "Payment": PAYMENT})


def preview(client, pid, data=FILE, name="cases.xlsx"):
    return client.post(url(pid, "/import/preview"), files={"file": (name, data)})


def run(client, pid, plan, data=FILE, name="cases.xlsx"):
    return client.post(url(pid, "/import"), files={"file": (name, data)}, data={"plan": json.dumps(plan)})


def plan_from(found, **changes):
    """The preview's suggestions, as the person would confirm them."""
    sheets = [{k: s[k] for k in ("sheet", "include", "feature_id", "new_feature")} for s in found["sheets"]]
    return {"columns": {c["name"]: c["role"] for c in found["columns"]}, "sheets": sheets, **changes}


def new_project(client, name="Bakery"):
    return client.post("/api/projects", json={"name": name}).json()["id"]


def test_preview_reads_each_sheet_its_columns_and_statuses(client):
    pid = new_project(client)
    response = preview(client, pid)
    assert response.status_code == 200
    found = response.json()
    assert [(s["sheet"], s["rows"], s["include"], s["new_feature"]) for s in found["sheets"]] == [
        ("Login", 3, True, "Login"), ("Payment", 1, True, "Payment"),
    ]  # fmt: skip
    roles = {c["name"]: c["role"] for c in found["columns"]}
    assert roles["Test ID"] == "id" and roles["Test Cases"] == "title" and roles["Status"] == "status"
    assert roles["Module / Pages"] == "ai" and roles["Remarks"] == "comment"
    statuses = {s["label"]: s["status"] for s in found["statuses"]}
    assert statuses == {"Pass": "Passed", "Fail": "Failed", "Maybe": None, "On Hold": "Blocked"}
    assert found["sheets"][0]["samples"][0] == {"title": "Valid user signs in", "status": "Pass"}
    assert client.get(url(pid)).status_code == 404  # nothing saved


def test_import_makes_a_draft_of_unlinked_cases_with_their_results(client):
    pid = new_project(client)
    response = run(client, pid, plan_from(preview(client, pid).json()))
    assert response.status_code == 201
    body = response.json()
    assert body["summary"]["imported"] == 4 and body["summary"]["skipped"] == 1
    assert any('"Maybe" saved as Not tested' in w for w in body["summary"]["warnings"])
    cases = body["test_cases"]
    assert (cases["version"], cases["status"], cases["needs_review"]) == (1, "Draft", False)
    names = {f["id"]: f["name"] for f in client.get(f"/api/projects/{pid}/features").json()}
    rows = [(c["code"], names[c["feature_id"]], c["title"], c["execution_status"], c["scenario"]["state"])
            for c in cases["test_cases"]]  # fmt: skip
    assert rows == [
        ("TC-001", "Login", "Valid user signs in", "Passed", "none"),
        ("TC-002", "Login", "Wrong password is refused", "Failed", "none"),
        ("TC-003", "Login", "Locked user", "Not tested", "none"),
        ("TC-004", "Payment", "Pay by card", "Blocked", "none"),
    ]
    second = cases["test_cases"][1]
    assert second["fields"] == {"Test ID": "TC_02", "Module / Pages": "Sign in"}  # original ID and merged cell kept
    assert (second["actual_result"], second["comment"], second["steps"]) == ("No error", "BUG-9", "1. Wrong password")
    assert second["executed_at"] is not None and cases["test_cases"][2]["executed_at"] is None


def test_imported_features_are_approved_without_scenarios(client):
    pid = new_project(client)
    run(client, pid, plan_from(preview(client, pid).json()))
    body = client.get(url(pid)).json()
    login = next(f for f in body["features"] if f["name"] == "Login")
    assert (login["status"], login["needs_review"]) == ("Draft", False)
    response = client.post(url(pid, "/approval"), params={"feature_id": login["feature_id"]})
    assert response.status_code == 200, response.json()
    assert client.post(url(pid, "/approval")).json()["status"] == "Approved"


def test_a_sheet_goes_to_an_existing_feature_of_the_same_name(client):
    pid = new_project(client)
    login = client.post(f"/api/projects/{pid}/features", json={"name": "login"}).json()["id"]
    found = preview(client, pid).json()
    assert (found["sheets"][0]["feature_id"], found["sheets"][0]["new_feature"]) == (login, "")
    run(client, pid, plan_from(found))
    cases = client.get(url(pid)).json()["test_cases"]
    assert [c["feature_id"] for c in cases[:3]] == [login] * 3
    assert [f["name"] for f in client.get(f"/api/projects/{pid}/features").json()].count("login") == 1


def test_changed_roles_and_skipped_sheets(client):
    pid = new_project(client)
    plan = plan_from(preview(client, pid).json())
    plan["columns"]["Remarks"] = "skip"
    plan["columns"]["Status"] = "skip"
    plan["sheets"][1]["include"] = False
    body = run(client, pid, plan).json()
    cases = body["test_cases"]["test_cases"]
    assert len(cases) == 3 and {c["execution_status"] for c in cases} == {"Not tested"}
    assert cases[1]["comment"] == "" and "Remarks" not in cases[1]["fields"]


def test_import_again_adds_or_replaces(client):
    pid = new_project(client)
    plan = plan_from(preview(client, pid).json())
    run(client, pid, plan)
    feature_of = {s["sheet"]: s["feature_id"] for s in run(client, pid, plan).json()["summary"]["sheets"]}
    assert len(client.get(url(pid)).json()["test_cases"]) == 8  # added
    plan = plan_from(preview(client, pid).json())
    assert [s["feature_id"] for s in plan["sheets"]] == [feature_of["Login"], feature_of["Payment"]]
    plan["sheets"][0]["replace"] = True
    body = run(client, pid, plan).json()
    assert body["summary"]["replaced"] == 6
    cases = body["test_cases"]["test_cases"]
    assert len(cases) == 3 + 2 + 1  # Login replaced; Payment added again
    assert cases[-1]["code"] == "TC-012"  # codes are never reused


def test_import_never_changes_an_approved_version(client, project, ai):
    client.post(url(project))
    assert client.post(url(project, "/approval")).status_code == 200
    body = run(client, project, plan_from(preview(client, project).json())).json()["test_cases"]
    assert (body["version"], body["status"]) == (2, "Draft")
    general = [f for f in body["features"] if f["name"] not in ("Login", "Payment")]
    assert general and all(f["status"] == "Approved" for f in general)  # untouched features keep their approval
    assert [c["code"] for c in body["test_cases"]][-4:] == ["TC-004", "TC-005", "TC-006", "TC-007"]
    v1 = client.get(url(project, "/versions")).json()[-1]
    assert (v1["version"], v1["status"]) == (1, "Approved")


def test_the_ai_keeps_imported_cases_when_it_makes_cases_again(client, project, ai):
    run(client, project, plan_from(preview(client, project).json()))
    body = client.post(url(project)).json()
    imported = [c for c in body["test_cases"] if c["scenario"]["state"] == "none"]
    made = [c for c in body["test_cases"] if c["scenario"]["state"] == "ok"]
    assert len(imported) == 4 and imported[0]["execution_status"] == "Passed"
    assert [c["code"] for c in made] == ["TC-005", "TC-006", "TC-007"]  # after the imported ones
    assert body["needs_review"] is False


def test_editing_an_approved_imported_case_saves_a_new_draft(client):
    pid = new_project(client)
    run(client, pid, plan_from(preview(client, pid).json()))
    client.post(url(pid, "/approval"))
    body = client.patch(url(pid, "/items/TC-001"), json={"title": "Valid user signs in fast"}).json()
    assert (body["version"], body["status"]) == (2, "Draft")
    login = next(f for f in body["features"] if f["name"] == "Login")
    payment = next(f for f in body["features"] if f["name"] == "Payment")
    assert (login["status"], payment["status"]) == ("Draft", "Approved")
    assert client.delete(url(pid, "/items/TC-004")).json()["version"] == 3  # Payment was approved in v2


def test_requirement_and_scenario_columns_link_known_codes(client, project, ai):
    header = ["ID", "Requirement ID", "Scenario ID", "Title", "Steps", "Expected"]
    data = workbook({"Cart": [
        ["1", "REQ-001", "TS-001", "Add one item", "1. Add", "Added"],
        ["2", "REQ-404", "TS-999", "Unknown codes", "1. Add", "Added"],
    ]}, header=header)  # fmt: skip
    found = preview(client, project, data).json()
    assert {c["name"]: c["role"] for c in found["columns"]}["Scenario ID"] == "scenario"
    body = run(client, project, plan_from(found), data).json()
    linked, unknown = body["test_cases"]["test_cases"]
    assert (linked["scenario"]["code"], linked["scenario"]["state"], linked["requirement_codes"]) == (
        "TS-001", "ok", ["REQ-001"],
    )  # fmt: skip
    assert unknown["scenario"]["state"] == "none" and unknown["requirement_codes"] == []
    assert unknown["fields"]["Scenario ID"] == "TS-999" and unknown["fields"]["Requirement ID"] == "REQ-404"
    assert len(body["summary"]["warnings"]) == 2


def test_bad_files_and_plans_save_nothing(client):
    pid = new_project(client)
    assert preview(client, pid, b"hello", "cases.csv").status_code == 422
    assert preview(client, pid, b"not excel", "cases.xlsx").status_code == 422
    plan = plan_from(preview(client, pid).json())
    bad = client.post(url(pid, "/import"), files={"file": ("cases.xlsx", FILE)}, data={"plan": "{nope"})
    assert bad.status_code == 422
    no_title = {**plan, "columns": {**plan["columns"], "Test Cases": "skip"}}
    assert "title" in run(client, pid, no_title).json()["detail"]
    assert run(client, pid, {**plan, "sheets": [{**plan["sheets"][0], "sheet": "Nope"}]}).status_code == 422
    assert run(client, pid, {**plan, "sheets": []}).status_code == 422
    assert run(client, pid, {**plan, "columns": {"Status": "magic"}}).status_code == 422
    other = new_project(client, "Other")
    foreign = client.post(f"/api/projects/{other}/features", json={"name": "X"}).json()["id"]
    assert run(client, pid, {**plan, "sheets": [{**plan["sheets"][0], "feature_id": foreign}]}).status_code == 422
    assert client.get(url(pid)).status_code == 404
    assert client.post(url(999, "/import/preview"), files={"file": ("a.xlsx", FILE)}).status_code == 404
