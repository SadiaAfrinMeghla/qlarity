# Qlarity

A project-based QA documentation assistant. It turns software requirements into reviewed, approved and traceable QA documents:

**Requirements → Analysis → Clarifications → QA Test Plan → Test Scenarios → Test Cases → RTM**

AI agents draft each document. A person reviews and approves every one, and each step stays locked until the step before it is approved.

## Current status

**Chunk 4: SQLite database.** The backend creates a local database with its first table (`projects`) on startup. The UI still runs on sample data in the browser; it connects to the API in chunk 5.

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

To start again with the sample data: **Settings → Reset demo data**.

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
| 5 | Project API connected to the UI | Next |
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
