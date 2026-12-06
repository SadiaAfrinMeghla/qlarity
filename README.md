# Qlarity

A project-based QA documentation assistant. It turns software requirements into reviewed, approved and traceable QA documents:

**Requirements → Analysis → Clarifications → QA Test Plan → Test Scenarios → Test Cases → RTM**

AI agents draft each document. A person reviews and approves every one. In strict mode each step stays locked until
the step before it is approved; in flexible mode the app warns about unapproved inputs and lets you go on.

Work is organised the way a QA engineer works: a project is split into **features**, files and requirements belong
to features, and each feature can be analysed and approved on its own. Test cases follow **your team's format**,
read from an Excel sheet you already use, and test cases you already have can be **imported** from Excel. When you only need one document, the **QA tools** in the sidebar make it
straight from a requirements file, without a project.

## Current status

**Chunk 16: import existing test cases from Excel**, on top of chunk 15 (stable requirement codes and real change
tracking, approval per feature, templates, Jira keys, test case formats from Excel, QA tools that work on their own,
and the new look for the sidebar and the Projects page).

## Run it locally

Requirements: Python 3.12 and an internet connection (for fonts, icons and the Excel export library).

```powershell
# 1. Create and activate a virtual environment (first time only)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install the backend packages
pip install -r backend\requirements.txt

# 3. Start the server
uvicorn backend.app.main:app --reload --port 8000
```

| Open | What it is |
|---|---|
| http://localhost:8000 | Qlarity web app |
| http://localhost:8000/docs | API documentation (Swagger UI) |
| http://localhost:8000/redoc | API documentation (ReDoc) |

Projects, features, files, requirements, clarifications, the QA plan, test scenarios, test cases, templates and test
case formats are stored in the SQLite database at `data/qlarity.db`. The RTM and the requirement analysis version
history are still kept in the browser's local storage for now (see the known limit under Requirement analysis).

### The new look

The sidebar and the Projects page have the new design for everyone: the Qlarity logo, the Figtree and Outfit fonts,
calm project cards with QA progress, and small animations (cards rise in and lift, progress bars fill, the bin lifts
its lid). The rest of the app is being moved over one page at a time.

| Open | What you see |
|---|---|
| http://localhost:8000 | The live look: new sidebar and Projects page, other pages as before |
| http://localhost:8000/?theme=new | Preview of the full new design on every page (remembered in this browser) |
| http://localhost:8000/?theme=old | Back to the live look |

The preview styles are in `frontend/assets/css/theme-new.css`. The live styles, `theme-live.css`, are made from them
by a script; run it after changing `theme-new.css`:

```powershell
python scripts/make_live_css.py
```

Animations are switched off for anyone who turns on "reduce motion" in their system settings.

## Project structure

```
qlarity/
├── backend/
│   ├── app/
│   │   ├── agents/             # AI agents: requirement analysis, QA plan, scenarios, test cases
│   │   ├── api/                # API routes, one file per area
│   │   ├── core/
│   │   │   └── config.py       # settings: paths, database URL
│   │   ├── db/
│   │   │   └── session.py      # database engine, sessions
│   │   ├── models/             # database tables
│   │   ├── schemas/            # request and response shapes
│   │   ├── services/           # the rules: gates, approvals, versions, exports
│   │   └── main.py             # FastAPI app: startup, API routes, serves the frontend
│   ├── migrations/             # Alembic database migrations
│   ├── tests/                  # pytest tests
│   └── requirements.txt        # pinned Python dependencies
├── data/                       # local SQLite database and uploads (created on first run, not committed)
├── frontend/
│   ├── index.html              # page structure, chooses the live look or the full preview
│   └── assets/
│       ├── css/
│       │   ├── styles.css      # design system and layout
│       │   ├── theme-new.css   # the full new design (preview, ?theme=new)
│       │   └── theme-live.css  # made from theme-new.css: the sidebar and the Projects page, for everyone
│       ├── img/                # Qlarity logo (full and the Q mark)
│       └── js/
│           ├── api.js          # calls to the server
│           └── app.js          # UI logic, workflow gates
├── scripts/
│   └── make_live_css.py        # builds theme-live.css from theme-new.css
├── .gitignore
└── README.md
```

## Roadmap

| # | Chunk | Status |
|---|---|---|
| 1 | Project setup and UI prototype | Done |
| 2 | Split the frontend into HTML, CSS and JS files | Done |
| 3 | FastAPI server that serves the frontend | Done |
| 4 | SQLite database | Done |
| 5A | Project API | Done |
| 5B | Connect the UI to the API | Done |
| 6 | File upload and text extraction (TXT, DOCX, PDF) | Done |
| 7 | Gemini connection with validated JSON output | Done |
| 8 | Requirement Analysis Agent | Done |
| 9 | Clarifications and approval on the server | Done |
| 10 | QA Planning Agent | Done |
| 11 | Test Scenario Agent | Done |
| 12 | Test Case Generation Agent | Done |
| 13 | RTM and Markdown/Excel export | In part: test cases export to Excel in the team's format; the RTM is still built in the browser |
| 14 | Features, workflow modes, built-from records and input warnings | Done |
| 15 | Stable codes, change tracking, approval per feature, templates, test case formats, QA tools, new look (sidebar and Projects) | Done |
| 16 | Import existing test cases from Excel | Done |

Next, in this order (each step is reviewed before the next starts):

1. Project setup and feature inventory
2. Feature workspace screens
3. Discovery mode
4. Execution, regression and defect log
5. Reports

The new look moves to the remaining pages one page at a time. The login screen design is ready and will be built
when login work starts.

## Planned tech stack

| Area | Choice |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Database | SQLite |
| Database access | SQLModel (SQLAlchemy + Pydantic) |
| AI model | Google Gemini (free tier) |
| Exports | Markdown, Excel |

## API

With the server running, open the interactive docs:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Projects

| Method | URL | Description |
|---|---|---|
| GET | `/api/projects` | List all projects |
| POST | `/api/projects` | Create a project (201) |
| GET | `/api/projects/{id}` | Get one project |
| PATCH | `/api/projects/{id}` | Edit a project (send only changed fields) |
| DELETE | `/api/projects/{id}` | Delete a project (204) |

Project names are unique, ignoring case. A duplicate returns 409, a missing project returns 404, and invalid data returns 422.

### Requirement files

| Method | URL | Description |
|---|---|---|
| GET | `/api/projects/{id}/files` | List a project's files |
| POST | `/api/projects/{id}/files` | Upload a PDF, DOCX or TXT file, up to 20 MB (201) |
| GET | `/api/projects/{id}/files/{file_id}/text` | Get the text read from a file |
| DELETE | `/api/projects/{id}/files/{file_id}` | Delete a file (204) |

Uploading a file with the same name replaces the old one. Each file gets a status:
**Ready** (text found), **No text found** (for example, a scanned PDF) or **Failed** (damaged or password protected).
Wrong type returns 415, over 20 MB returns 413, and an empty or mislabelled file returns 422.

Uploaded files are stored in `data/uploads/<project id>/`, which Git ignores.

### Requirement analysis

| Method | URL | Description |
|---|---|---|
| POST | `/api/projects/{id}/analysis` | Run the Requirement Analysis Agent on the Ready files plus optional `pasted_text` (201) |
| GET | `/api/projects/{id}/analysis` | Get the latest analysis |

The agent returns requirements (REQ-001…), missing details, vague statements, conflicts, edge cases and
clarification questions (Q-01…). IDs are assigned by the server, not the AI. Every requirement marked
"Needs clarification" or "Vague" is guaranteed at least one question.
Input is limited to 150,000 characters. No readable text or too much text returns 422 without calling the AI.
Each requirement includes a `quote`: the exact sentence it came from. A quote is kept only if it really appears
in the documents, so the AI cannot present invented text as evidence.

**Known limit:** document version history (v1, v2, approved by…) is still stored in each browser.
A second browser rebuilds it as v1. Chunk 14 moves it to the server.

### Requirements, clarifications and approval

All under `/api/projects/{id}`:

| Method | URL | Description |
|---|---|---|
| GET | `/requirements` | List requirements (REQ-001…) |
| POST | `/requirements` | Add a requirement by hand (kept when the analysis runs again) |
| PATCH | `/requirements/{code}` | Edit a requirement (send only changed fields) |
| DELETE | `/requirements/{code}` | Delete a requirement |
| GET | `/questions` | List clarification questions with answers and status |
| PUT | `/questions/{code}/answer` | Save an answer |
| POST | `/questions/{code}/reopen` | Reopen an answered question to edit it |
| GET | `/requirements/approval` | Whether the requirements can be approved, and why not |
| POST | `/requirements/approval` | Approve (409 if any question is open) |
| DELETE | `/requirements/approval` | Reopen approved requirements |
| GET | `/questions/export.xlsx` | Download all questions as an Excel file (to send to a BA or client) |
| GET | `/questions/export.txt` | The open questions as email-ready text |

Rules enforced by the server: requirements can be approved only after every clarification question is answered.
Any change to requirements or answers clears the approval. Re-running the analysis keeps manual requirements and
any answer whose question has the same wording.

### QA test plan

All under `/api/projects/{id}/test-plan`:

| Method | URL | Description |
|---|---|---|
| POST | `` | Generate a plan with the AI, with optional `notes` (201). Refused (409) until the requirements are approved |
| GET | `` | The current plan, including `needs_review` and `warnings` |
| GET | `/versions` | Every version, newest first |
| PUT | `/sections/{key}` | Edit one section. A draft changes in place; editing an approved plan saves a new draft version |
| POST | `/approval` | Approve the current plan |

The plan has 17 fixed sections, including **Frontend Testing** and **Backend and API Testing**. The AI uses only
the approved requirements, the answered clarifications and the planning notes. Team facts that are not given
(people, dates, environments, effort) are written as "To be confirmed". Any requirement code in the plan that does
not exist in the project is listed as a warning. If the requirements are approved again later, the plan is marked
as needing review and cannot be approved until it is regenerated.

### Test scenarios

All under `/api/projects/{id}/scenarios`:

| Method | URL | Description |
|---|---|---|
| POST | `` | Generate scenarios with the AI (201). Refused (409) until the requirements and the QA plan are approved |
| GET | `` | The current set, including `needs_review`, `review_reasons`, `warnings` and `uncovered` |
| GET | `/versions` | Every version, newest first (an empty list if there are none yet) |
| POST | `/items` | Add a scenario by hand (201) |
| PATCH | `/items/{code}` | Edit a scenario. A draft changes in place; editing an approved set saves a new draft version |
| DELETE | `/items/{code}` | Delete a scenario |
| POST | `/review` | Mark the scenarios as reviewed after the requirements or plan changed |
| POST | `/approval` | Approve the current set |

Each scenario links to one or more requirements. A link saves the REQ code, the requirement title at that time and
the requirements baseline, so the server can tell when a linked requirement was renamed or deleted. The AI uses
only the approved requirements, the answered clarifications and the approved plan. Requirement codes that do not
exist are dropped and reported as warnings, and requirements without any scenario are listed in `uncovered`.
When the requirements or the plan are approved again, the set needs review: each changed link must be checked and
saved before **Mark as reviewed** works, and the set cannot be approved until then. If nothing changed, the review
is refused.

### Test cases

All under `/api/projects/{id}/test-cases`:

| Method | URL | Description |
|---|---|---|
| POST | `` | Generate test cases with the AI (201). Refused (409) until the test scenarios are approved and up to date |
| GET | `` | The current set, including `needs_review`, `review_reasons`, `uncovered` and `results` |
| GET | `/versions` | Every version, newest first (an empty list if there are none yet) |
| POST | `/items` | Add a test case by hand (201) |
| PATCH | `/items/{code}` | Edit a test case's design. A draft changes in place; editing an approved set saves a new draft version |
| DELETE | `/items/{code}` | Delete a test case |
| PUT | `/items/{code}/result` | Record a result: status, actual result, bug ticket and comment |
| POST | `/review` | Mark the test cases as reviewed after the scenarios changed |
| POST | `/approval` | Approve the current set |
| POST | `/import/preview` | Read an Excel file of existing test cases (.xlsx or .xlsm, up to 10 MB) without saving. No AI is used |
| POST | `/import` | Import it (201): the file again, plus `plan`, the choices confirmed in the preview (JSON) |

The AI gets the scenarios in batches of 8, one request per batch, with only the requirements, clarification
answers and plan sections each batch needs, so large projects stay inside the AI's output limit. The run is all or
nothing: if any request fails, nothing is saved. The server assigns the codes (TC-001 ...), numbers the steps, and
takes each case's scenario title and requirement codes from the database, never from the AI.

A test case has two kinds of fields. Its **design** (title, preconditions, test data, steps, expected result,
priority, automation) is versioned like the scenarios. Its **result** (Not tested, Passed, Passed with notes,
Partial passed, Failed or Blocked, with the actual result, bug ticket and comment) is not: recording a result
never makes a new version or clears the approval, and new versions carry the results over. `results` counts the
cases in each status.

Each case links to one scenario and keeps a snapshot of that scenario's title and requirement codes. When the
scenarios change and are approved again, the test cases need review: each changed link must be re-saved before
**Mark as reviewed** works, and the set cannot be approved until then.

### Importing existing test cases

A team that already has test cases in Excel brings them in with **Import from Excel** on the Test Cases tab. It
works before any requirements or scenarios exist.

- **One sheet is one feature.** A sheet goes into the feature of the same name, or a new feature is made for it.
  Both can be changed in the preview.
- **Each column gets a role**, guessed from its header (or taken from the project's test case format): title, steps,
  expected result, actual result, status, comment and so on. Columns with no role of their own (for example
  "Module / Pages") are kept on the test case under their own name. The preview shows every guess, and each one
  can be changed, or the column left out.
- **Results come in too.** Status words are mapped (for example "Pass" is Passed and "On Hold" is Blocked); an
  unknown word becomes Not tested, with a warning.
- **IDs:** each case gets a new code after the highest the project has used (TC-…). The original ID is kept as an
  extra column. Rows without a title (blank or section rows) are skipped and counted.
- **Nothing is saved until the preview is confirmed.** The import is a new **Draft** version, so an approved version
  never changes; features the import does not touch keep their approval.
- **Imported cases are not linked to scenarios.** They keep their own feature, never need review, and can be
  approved without scenarios. When the AI makes test cases again, imported cases are kept, with their results. A
  scenario column whose codes exist links the case; a requirement column fills its requirement codes (Qlarity codes
  or Jira keys). Unknown codes are kept as text.
- **Importing again:** for a feature that already has imported cases, choose to add the new ones or replace the
  earlier imported ones.

Up to 30 sheets and 2,000 test cases at a time.

### Features and approval per feature

Requirements, test scenarios and test cases can be approved one feature at a time. The approval routes take an
optional `feature_id` query parameter; without it they cover the whole project, as before.

| Where | What `feature_id` does |
|---|---|
| `POST` / `DELETE /api/projects/{id}/requirements/approval` | Approve or reopen only that feature's requirements (its questions must be answered) |
| `POST /api/projects/{id}/scenarios`, `/review`, `/approval` | Generate, review or approve only that feature's scenarios; the others are kept |
| `POST /api/projects/{id}/test-cases`, `/review`, `/approval` | The same for test cases |

The analysis (`POST /api/projects/{id}/analysis`) also takes `feature_ids` (only those features' files are read and
only their requirements change), an optional `template_id` and `notes`. Existing approvals were carried over by the
migration: approved requirements make each feature approved.

### Requirement codes and change tracking

- **Stable codes:** a REQ code is never handed out again, even after the requirement is deleted. Each analysis
  keeps a summary of what changed since the last one.
- **Fingerprints:** plans, scenario sets and scenario links remember the exact requirements they were built on.
  **Needs Review** now appears only when a requirement they use really changed, not every time the requirements
  are approved again.
- **Jira keys:** a requirement can have an outside reference (for example a Jira key) typed by a person. The
  requirements search finds it.

### Templates

Templates guide the AI (for example, a company's analysis layout). They are shared by every project.

| Method | URL | Description |
|---|---|---|
| GET | `/api/templates` | List templates |
| POST | `/api/templates` | Add a template (201) |
| PATCH | `/api/templates/{id}` | Change a template |
| DELETE | `/api/templates/{id}` | Delete a template (204) |

### Test case formats

A team's test case sheet becomes a format: its columns (who fills each one: the app, the AI, the tester, or a fixed
value), dropdown values, ID style (a prefix and number of digits, for example `TC-001`, numbered per feature or across
the project) and a few example rows. The Test Case Agent then writes in that format, and the Excel export uses the same layout. A project
with no format uses the built-in industry-standard one.

| Method | URL | Description |
|---|---|---|
| GET | `/api/test-case-formats` | List formats |
| GET | `/api/test-case-formats/default` | The built-in industry-standard format |
| POST | `/api/test-case-formats/preview` | Read a format from an uploaded Excel sheet (.xlsx or .xlsm, up to 10 MB), without saving. No AI is used |
| GET | `/api/test-case-formats/{id}` | Get a format |
| POST | `/api/test-case-formats` | Save a format (201) |
| PATCH | `/api/test-case-formats/{id}` | Change a format |
| DELETE | `/api/test-case-formats/{id}` | Delete a format (204) |
| GET | `/api/projects/{id}/test-cases/export.xlsx` | Download the test cases as Excel in the project's format: one sheet per feature, the team's header style and dropdowns |

Choose a project's format in **Project settings** (`test_case_format_id`). The team's status words are mapped to
Qlarity's (for example "On Hold" counts as Blocked). Text that starts with `=` is written as plain text, so a
spreadsheet never runs it as a formula.

### QA tools

The sidebar's **QA tools** make one document straight from a requirements document (upload or paste), without a
project or approvals: Requirement Analysis, Clarifications, QA Test Plan, Test Scenarios, Test Cases and RTM. Each
run is kept in that tool's own history. When the work grows, **Move into a project** turns a run into a normal
project.

| Method | URL | Description |
|---|---|---|
| POST | `/api/tools/{tool}/runs` | Run a tool on uploaded `files` and/or `pasted_text`, with an optional `name` and `test_case_format_id` (201). `tool` is `analysis`, `clarify`, `plan`, `scenarios`, `test_cases` or `rtm` |
| POST | `/api/tools/runs/{id}/move` | Move a run into a project under a new name |

A run runs every step it needs (for example analysis, then scenarios, then test cases). If the first step fails,
nothing is kept; if a later step fails, the earlier results are kept and the message says so. Runs are not listed
on the Projects page.

## Development

Install the app plus the developer tools (pytest, ruff):

```powershell
pip install -r backend/requirements-dev.txt
```

Before every commit, run the same checks as CI:

```powershell
ruff check .           # lint: likely bugs, security issues, import order
ruff format .          # format the code (CI runs `ruff format --check .`)
pytest -q              # all tests
```

Tip: install the **Ruff** extension in VS Code and turn on Format On Save.

## Database migrations (Alembic)

The app applies migrations automatically when it starts. To change a table:

1. Edit the model in `backend/app/models/`.
2. Generate a migration, then **read the file it creates** before using it:
   ```
   alembic revision --autogenerate -m "describe the change"
   ```
3. Restart the server (or run `alembic upgrade head`).

`alembic check` reports whether the database matches the models. A test fails in CI if a model changes without a migration.
Back up `data/qlarity.db` before applying migrations to real data.

## AI setup

Qlarity talks to AI models through one interface, so the model can be switched in settings.
The first provider is Google Gemini (free tier).

1. Get a free API key from Google AI Studio.
2. Copy `.env.example` to `.env` and fill in:
   ```
   GEMINI_API_KEY=your-key
   AI_PROVIDER=gemini
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
   Flash-Lite models are fast and usually less busy on the free tier. Check AI Studio for current model ids.
3. Restart the server and check the connection at http://localhost:8000/docs:
   - `GET /api/ai/status` shows the provider and model, and whether a key is set (never the key).
   - `POST /api/ai/test` makes one small real call.

If Google is busy, Qlarity retries twice (after 2 and 5 seconds) before showing an error.
A used-up quota (429) is not retried, with one exception: while generating test cases in batches, a per-minute
limit that Google says resets within a minute is waited out once, so the requests already made are not wasted.
A daily quota is never waited for.

**Keep your key private.** `.env` is ignored by Git. Never put the key in any other file, chat or screenshot.

**Data note:** on Gemini's free tier, Google may use what you send to improve its products.
Use sample or public requirements, not confidential company documents.
