# Qlarity

A project-based QA documentation assistant. It turns software requirements into reviewed, approved and traceable QA documents:

**Requirements → Analysis → Clarifications → QA Test Plan → Test Scenarios → Test Cases → RTM**

AI agents draft each document. A person reviews and approves every one, and each step stays locked until the step before it is approved.

## Current status

**Chunk 5A: Project API (create, list, edit, delete) with automated tests.**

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

Project details are stored in the SQLite database at `data/qlarity.db`. Files, documents and test cases are still kept in the browser's local storage until later chunks move them to the database.

## Project structure

```
qlarity/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   │   └── config.py       # settings: paths, database URL
│   │   ├── db/
│   │   │   └── session.py      # database engine, table creation, sessions
│   │   ├── models/
│   │   │   └── project.py      # projects table
│   │   └── main.py             # FastAPI app: startup, API routes, serves the frontend
│   └── requirements.txt        # pinned Python dependencies
├── data/                       # local SQLite database (created on first run, not committed)
├── frontend/
│   ├── index.html              # page structure
│   └── assets/
│       ├── css/
│       │   └── styles.css      # design system and layout
│       └── js/
│           └── app.js          # UI logic, workflow gates, sample data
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
| 5B | Connect the UI to the API | Next |
| 6 | File upload and text extraction (TXT, DOCX, PDF) | |
| 7 | Gemini connection with validated JSON output | |
| 8 | Requirement Analysis Agent | |
| 9 | Clarifications and approval on the server | |
| 10 | QA Planning Agent | |
| 11 | Test Scenario Agent | |
| 12 | Test Case Generation Agent | |
| 13 | RTM and Markdown/Excel export | |
| 14 | Version history and change impact (Needs Review) | |
| 15 | Tests, screenshots and documentation | |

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

## Tests

From the project root, with the virtual environment active:

```powershell
pip install -r backend/requirements.txt
pytest -q
```
