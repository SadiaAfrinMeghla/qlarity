# Qlarity

A project-based QA documentation assistant. It turns software requirements into reviewed, approved and traceable QA documents:

**Requirements → Analysis → Clarifications → QA Test Plan → Test Scenarios → Test Cases → RTM**

AI agents draft each document. A person reviews and approves every one, and each step stays locked until the step before it is approved.

## Current status

**Chunk 2: UI prototype with separate HTML, CSS and JS.** The full interface runs in the browser with sample data. The AI agents are simulated; no model is called yet.

## Run it locally

Requirements: Python 3.12 and an internet connection (for fonts, icons and the Excel export library).

```powershell
# from the project folder
python -m http.server 5500 -d frontend
```

Then open http://localhost:5500 in your browser.

To start again with the sample data: **Settings → Reset demo data**.

## Project structure

```
qlarity/
├── frontend/
│   ├── index.html          # page structure
│   └── assets/
│       ├── css/
│       │   └── styles.css  # design system and layout
│       └── js/
│           └── app.js      # UI logic, workflow gates, sample data
├── .gitignore
└── README.md
```

## Roadmap

| # | Chunk | Status |
|---|---|---|
| 1 | Project setup and UI prototype | Done |
| 2 | Split the frontend into HTML, CSS and JS files | Done |
| 3 | FastAPI server that serves the frontend | Next |
| 4 | SQLite database | |
| 5 | Project API connected to the UI | |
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
| AI model | Google Gemini (free tier) |
| Exports | Markdown, Excel |
