"""Test case formats: the team's own layout, read from its Excel sheet, used by the AI and shown in the app.

The sheet in these tests copies a real team's layout ("layout A"): a title banner in row 1, the header in row 2,
"Module / Pages" and "Admin / User" merged over the rows of one group, a Status dropdown, and IDs written as a
formula ="TC-" & TEXT(ROW(A1), "000").
"""

import io
from pathlib import Path

import pytest
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from backend.app.agents import test_cases as agent
from backend.app.ai.fake import FakeProvider
from backend.app.services import test_case_formats as formats

from .test_feature_workflow import PLAN, analysis, api, case, requirement, scenario
from .test_features_api import add, new_project, upload

HEADERS = [
    "Test ID",
    "Module / Pages",
    "Admin / User",
    "Test Cases",
    "Steps To Reproduce",
    "Expected Result",
    "Actual Result",
    "Status",
    "Remarks",
]
STATUSES = ["Pass", "Fail", "On Hold", "Partially Working"]
REAL_FILE = Path(__file__).resolve().parents[2] / "uploads" / "Akij_Bakers_Test_Cases.xlsx"


def layout_a(rows=3) -> bytes:
    book = Workbook()
    ws = book.active
    ws.title = "Media - Admin"
    ws["A1"] = "Bakery Website - CMS Test Cases"
    ws.merge_cells("A1:I1")
    for number, name in enumerate(HEADERS, start=1):
        cell = ws.cell(2, number, name)
        cell.fill = PatternFill("solid", fgColor="FF1C4587")
        cell.font = Font(name="Times New Roman", bold=True, color="FFFFFFFF")
    ws.column_dimensions["D"].width = 45
    for r in range(3, 3 + rows):
        ws.cell(r, 1, f'="TC-" & TEXT(ROW(A{r - 2}), "000")')
        ws.cell(r, 4, f"Verify if banner {r} can be uploaded.")
        ws.cell(r, 5, "1. Open Media.\n2. Upload a banner.")
        ws.cell(r, 6, "The banner is shown.")
    ws.cell(3, 2, "Media Library")
    ws.cell(3, 3, "Admin Side")
    ws.merge_cells(start_row=3, start_column=2, end_row=2 + rows, end_column=2)
    ws.merge_cells(start_row=3, start_column=3, end_row=2 + rows, end_column=3)
    rule = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"')
    rule.add(f"H3:H{2 + rows}")
    ws.add_data_validation(rule)
    book.create_sheet("Notes")["A1"] = "nothing here"
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def preview(client, data, name="Bakery_Test_Cases.xlsx", sheet=None):
    return client.post(
        "/api/test-case-formats/preview",
        files={"file": (name, data, "application/octet-stream")},
        data={"sheet": sheet} if sheet else None,
    )


def save(client, fmt):
    response = client.post("/api/test-case-formats", json=fmt)
    assert response.status_code == 201, response.text
    return response.json()


# ---- reading the sheet ----


def test_layout_a_is_read_from_the_sheet(client):
    response = preview(client, layout_a())
    assert response.status_code == 200
    body = response.json()
    assert (body["sheets"], body["sheet"], body["rows"]) == (["Media - Admin", "Notes"], "Media - Admin", 3)
    fmt = body["format"]
    assert [(c["name"], c["role"], c["group"]) for c in fmt["columns"]] == [
        ("Test ID", "id", False),
        ("Module / Pages", "ai", True),
        ("Admin / User", "ai", True),
        ("Test Cases", "title", False),
        ("Steps To Reproduce", "steps", False),
        ("Expected Result", "expected", False),
        ("Actual Result", "actual", False),
        ("Status", "status", False),
        ("Remarks", "comment", False),
    ]
    assert fmt["columns"][7]["values"] == STATUSES and fmt["columns"][3]["width"] == 45
    assert (fmt["id_prefix"], fmt["id_digits"], fmt["numbering"]) == ("TC-", 3, "per_feature")
    look = {"header_fill": "FF1C4587", "header_font_color": "FFFFFFFF", "font": "Times New Roman", "header_bold": True}
    assert fmt["style"] == {"title": "Bakery Website - CMS Test Cases", **look}
    assert fmt["examples"][0] == {
        "Module / Pages": "Media Library",  # a merged cell's value reaches every row of the group
        "Admin / User": "Admin Side",
        "Test Cases": "Verify if banner 3 can be uploaded.",
        "Steps To Reproduce": "1. Open Media.\n2. Upload a banner.",
        "Expected Result": "The banner is shown.",
    }
    assert fmt["status_map"] == {"Pass": "Passed", "Fail": "Failed", "On Hold": "Blocked",
                                 "Partially Working": "Partial passed"}  # fmt: skip
    assert (fmt["name"], fmt["source"]) == ("Bakery_Test_Cases", "Bakery_Test_Cases.xlsx / Media - Admin")


@pytest.mark.parametrize(
    ("header", "role"),
    [("TC #", "id"), ("Req ID", "requirement"), ("Bug / Jira", "bug"), ("Pre-conditions", "preconditions"),
     ("Pass/Fail", "status"), ("Tested By", "tester"), ("Summary", "title"), ("Browser", "ai")],
)  # fmt: skip
def test_column_roles_are_guessed_from_any_wording(header, role):
    assert formats.guess_role(header) == role


def test_a_wrong_file_sheet_or_layout_is_explained(client):
    assert "Upload an Excel file" in preview(client, b"a,b", name="cases.csv").json()["detail"]
    assert "not an Excel (.xlsx) file" in preview(client, b"not a workbook").json()["detail"]
    assert preview(client, layout_a(), sheet="Nope").json()["detail"] == 'The file has no sheet named "Nope".'
    notes = preview(client, layout_a(), sheet="Notes")
    assert notes.status_code == 422 and "No header row was found" in notes.json()["detail"]


@pytest.mark.skipif(not REAL_FILE.exists(), reason="the team's own sheet is not on this computer")
def test_the_teams_real_sheet_is_read():
    found = formats.read_excel(REAL_FILE.read_bytes(), REAL_FILE.name)
    fmt = found["format"]
    assert len(found["sheets"]) > 1 and found["rows"] > 0
    roles = [c["role"] for c in fmt["columns"]]
    assert {"id", "title", "steps", "expected", "status"} <= set(roles)
    assert (fmt["id_prefix"], fmt["id_digits"]) == ("TC-", 3) and fmt["examples"]
    assert formats.validate(fmt)["columns"]


# ---- keeping formats ----


def test_a_format_is_saved_changed_and_deleted(client):
    fmt = save(client, preview(client, layout_a()).json()["format"])
    assert [f["name"] for f in client.get("/api/test-case-formats").json()] == ["Bakery_Test_Cases"]
    taken = client.post("/api/test-case-formats", json={**fmt, "name": "bakery_test_cases"})
    assert taken.status_code == 409

    changed = client.patch(f"/api/test-case-formats/{fmt['id']}", json={"name": "Bakery", "numbering": "project"})
    assert (changed.json()["name"], changed.json()["numbering"]) == ("Bakery", "project")
    assert client.delete(f"/api/test-case-formats/{fmt['id']}").status_code == 204
    assert client.get(f"/api/test-case-formats/{fmt['id']}").status_code == 404


def test_a_format_without_steps_or_with_a_repeated_column_is_refused(client):
    fmt = preview(client, layout_a()).json()["format"]
    no_steps = [c for c in fmt["columns"] if c["role"] != "steps"]
    refused = client.post("/api/test-case-formats", json={**fmt, "columns": no_steps})
    assert refused.status_code == 422 and refused.json()["detail"].endswith("Pick a column for: steps.")
    twice = [*fmt["columns"], {**fmt["columns"][0], "name": "Case No"}]
    assert client.post("/api/test-case-formats", json={**fmt, "columns": twice}).json()["detail"] == (
        'Only one column can be "id".'
    )
    style = save(client, {**fmt, "style": {"header_fill": "red;<script>", "font": "Arial"}})["style"]
    assert (style["header_fill"], style["font"]) == ("", "Arial")  # only real colours are kept


def test_the_default_format_is_the_industry_standard(client):
    body = client.get("/api/test-case-formats/default").json()
    assert body["id"] is None and body["numbering"] == "project"
    assert [c["name"] for c in body["columns"]][:4] == ["Test Case ID", "Requirement ID", "Scenario ID", "Title"]


def test_a_project_picks_a_format_and_goes_back_to_the_default_when_it_is_deleted(client):
    pid = new_project(client)
    assert client.patch(f"/api/projects/{pid}", json={"test_case_format_id": 999}).status_code == 422
    fmt = save(client, preview(client, layout_a()).json()["format"])
    assert (
        client.patch(f"/api/projects/{pid}", json={"test_case_format_id": fmt["id"]}).json()["test_case_format_id"]
        == fmt["id"]
    )
    client.delete(f"/api/test-case-formats/{fmt['id']}")
    assert client.get(f"/api/projects/{pid}").json()["test_case_format_id"] is None
    client.patch(f"/api/projects/{pid}", json={"test_case_format_id": None})
    assert client.get(f"/api/projects/{pid}").json()["test_case_format_id"] is None


# ---- writing test cases in the format ----


@pytest.fixture
def fakes(monkeypatch):
    found = {name: FakeProvider(answer={}) for name in ("analysis", "scenarios", "test_cases", "test_plans")}
    for name, fake in found.items():
        monkeypatch.setattr(f"backend.app.api.{name}.get_provider", lambda fake=fake, **kw: fake)
    found["test_plans"].answer = PLAN
    return found


@pytest.fixture
def bakery(client, fakes):
    """A project in layout A with Login (TS-001) and Payment (TS-002) scenarios approved."""
    pid = new_project(client)
    login, pay = add(client, pid, "Login"), add(client, pid, "Payment")
    upload(client, pid, "login.txt", [login])
    upload(client, pid, "pay.txt", [pay])
    fakes["analysis"].answer = analysis(requirement("A", "Sign in", "login.txt"), requirement("B", "Pay", "pay.txt"))
    client.post(api(pid, "analysis"), json={})
    client.post(api(pid, "requirements/approval"))
    fakes["scenarios"].answer = {"scenarios": [scenario("REQ-001", "Verify sign in"), scenario("REQ-002", "Pay")]}
    client.post(api(pid, "scenarios"))
    client.post(api(pid, "scenarios/approval"))
    fmt = save(client, preview(client, layout_a()).json()["format"])
    client.patch(f"/api/projects/{pid}", json={"test_case_format_id": fmt["id"]})
    return pid, login, pay


def with_fields(scenario_code, title, **fields):
    return {**case(scenario_code, title), "fields": fields}


def test_the_ai_is_told_the_teams_columns_values_and_examples(client, fakes, bakery):
    pid, _, _ = bakery
    fakes["test_cases"].answer = {"test_cases": [with_fields("TS-001", "Verify sign in", c1="Login", c2="Admin Side")]}
    client.post(api(pid, "test-cases"))
    call = fakes["test_cases"].calls[-1]
    rules = call["instructions"]
    assert '"Test Cases" is title; "Steps To Reproduce" is steps; "Expected Result" is expected_result' in rules
    assert '- c1: "Module / Pages" (short text; keep the same value for cases that belong together' in rules
    assert "It has no preconditions column: put any setup in the first steps" in rules
    assert "  Test Cases: Verify if banner 3 can be uploaded." in rules  # an example row from the sheet
    fields = call["schema"]["properties"]["test_cases"]["items"]["properties"]["fields"]
    assert fields["required"] == ["c1", "c2"] and fields["properties"]["c1"] == {"type": "string"}


def test_extra_columns_are_stored_and_ids_restart_in_each_feature(client, fakes, bakery):
    pid, _, _ = bakery
    fakes["test_cases"].answer = {
        "test_cases": [
            with_fields("TS-001", "Verify sign in", c1="Login page", c2="User Side"),
            with_fields("TS-001", "Verify sign out", c1="Login page", c2="Somebody"),
            with_fields("TS-002", "Verify pay", c1="Checkout"),
        ]
    }
    body = client.post(api(pid, "test-cases")).json()
    shown = [(c["code"], c["display_id"], c["fields"]) for c in body["test_cases"]]
    assert shown == [
        ("TC-001", "TC-001", {"Module / Pages": "Login page", "Admin / User": "User Side"}),
        ("TC-002", "TC-002", {"Module / Pages": "Login page", "Admin / User": "Somebody"}),
        ("TC-003", "TC-001", {"Module / Pages": "Checkout"}),  # Payment's sheet starts again at TC-001
    ]
    assert body["format"]["name"] == "Bakery_Test_Cases" and body["format"]["status_map"]["On Hold"] == "Blocked"


def test_a_value_outside_a_columns_list_is_left_empty():
    data = agent.TestCaseInput(
        project_name="Shop",
        scenarios=[{"code": "TS-001", "module": "Shop", "title": "Pay", "description": "", "type": "Positive",
                    "priority": "High", "requirement_codes": ["REQ-001"]}],
        requirements=[], answers=[], plan_sections=[],
        format={"name": "Ours", "columns": [{"name": "Side", "role": "ai", "values": ["Admin", "User"],
                                             "group": False}], "examples": []},
    )  # fmt: skip
    assert agent.schema(data)["properties"]["test_cases"]["items"]["properties"]["fields"]["properties"] == {
        "c1": {"type": "string", "enum": ["Admin", "User"]}
    }
    good = FakeProvider(answer={"test_cases": [with_fields("TS-001", "Verify pay", c1="user")]})
    assert agent.generate(good, data)["test_cases"][0]["fields"] == {"Side": "User"}  # matched whatever the case
    bad = FakeProvider(answer={"test_cases": [with_fields("TS-001", "Verify pay", c1="Guest")]})
    assert agent.generate(bad, data)["test_cases"][0]["fields"] == {}


def test_without_a_format_the_ai_gets_the_plain_rules(client, fakes, bakery):
    pid, _, _ = bakery
    client.patch(f"/api/projects/{pid}", json={"test_case_format_id": None})
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Verify sign in")]}
    body = client.post(api(pid, "test-cases")).json()
    assert fakes["test_cases"].calls[-1]["instructions"] == agent.INSTRUCTIONS
    assert "fields" not in fakes["test_cases"].calls[-1]["schema"]["properties"]["test_cases"]["items"]["properties"]
    assert body["format"]["name"] == "Industry standard" and body["test_cases"][0]["display_id"] == "TC-001"


def test_extra_columns_are_edited_and_a_testers_columns_saved_with_the_result(client, fakes, bakery):
    pid, _, _ = bakery
    fakes["test_cases"].answer = {"test_cases": [with_fields("TS-001", "Verify sign in", c1="Login", c2="User Side")]}
    client.post(api(pid, "test-cases"))
    edited = client.patch(api(pid, "test-cases/items/TC-001"), json={"fields": {"Admin / User": "", "Browser": "Edge"}})
    assert edited.json()["test_cases"][0]["fields"] == {"Module / Pages": "Login", "Browser": "Edge"}
    result = client.put(
        api(pid, "test-cases/items/TC-001/result"), json={"status": "Blocked", "fields": {"Tested By": "Mim"}}
    )
    assert result.json()["test_cases"][0]["fields"]["Tested By"] == "Mim"
    added = client.post(
        api(pid, "test-cases/items"),
        json={"scenario_code": "TS-002", "title": "Verify pay", "steps": "1. Pay", "expected_result": "Paid",
              "fields": {"Module / Pages": "Checkout"}},
    )  # fmt: skip
    assert added.json()["test_cases"][-1]["fields"] == {"Module / Pages": "Checkout"}


# ---- exporting in the format ----


def workbook_of(response):
    from openpyxl import load_workbook

    assert response.status_code == 200, response.text
    return load_workbook(io.BytesIO(response.content))


def test_the_excel_export_follows_the_teams_layout(client, fakes, bakery):
    pid, _, _ = bakery
    fakes["test_cases"].answer = {
        "test_cases": [
            with_fields("TS-001", "Verify sign in", c1="Login page", c2="User Side"),
            with_fields("TS-001", "Verify sign out", c1="Login page", c2="User Side"),
            with_fields("TS-002", "=HYPERLINK(1)", c1="Checkout"),
        ]
    }
    client.post(api(pid, "test-cases"))
    client.put(api(pid, "test-cases/items/TC-002/result"), json={"status": "Blocked", "actual_result": "Spinner"})
    response = client.get(api(pid, "test-cases/export.xlsx"))
    assert response.headers["content-disposition"] == 'attachment; filename="apex-test-cases-v1.xlsx"'
    book = workbook_of(response)
    assert book.sheetnames == ["Login", "Payment"]  # one tab per feature
    login = book["Login"]
    assert login["A1"].value == "Apex - Login Test Cases" and "A1:I1" in login.merged_cells
    assert [c.value for c in login[2]] == HEADERS
    assert login["A2"].fill.fgColor.rgb.endswith("1C4587") and login["A2"].font.name == "Times New Roman"
    assert [login.cell(r, 1).value for r in (3, 4)] == ["TC-001", "TC-002"]
    assert "B3:B4" in login.merged_cells and login["B3"].value == "Login page"  # grouped like the team's sheet
    assert (login["G4"].value, login["H4"].value) == ("Spinner", "On Hold")  # the team's own status label
    assert any("H3" in str(rule.sqref) for rule in login.data_validations.dataValidation)
    payment = book["Payment"]
    assert payment["A3"].value == "TC-001" and payment["D3"].data_type == "s"  # text, never a live formula


def test_the_industry_standard_export_is_one_sheet(client, fakes, bakery):
    pid, _, _ = bakery
    client.patch(f"/api/projects/{pid}", json={"test_case_format_id": None})
    fakes["test_cases"].answer = {"test_cases": [case("TS-001", "Verify sign in"), case("TS-002", "Verify pay")]}
    client.post(api(pid, "test-cases"))
    book = workbook_of(client.get(api(pid, "test-cases/export.xlsx")))
    sheet = book["Test Cases"]
    assert book.sheetnames == ["Test Cases"] and sheet["A1"].value == "Test Case ID"
    assert [sheet.cell(r, 1).value for r in (2, 3)] == ["TC-001", "TC-002"] and sheet["L2"].value == "Not tested"
    assert client.get(api(new_project(client, "Empty"), "test-cases/export.xlsx")).status_code == 404
