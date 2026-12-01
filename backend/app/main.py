"""Qlarity API: entry point of the backend."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# Folder that holds index.html and assets/ (two levels up from this file, then frontend/)
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(
    title="Qlarity API",
    version="0.1.0",
    description="Clarity before testing: turns requirements into approved, traceable QA documents.",
)


@app.get("/api/health", tags=["Health"], summary="Check that the API is running")
def health() -> dict[str, str]:
    """Returns ok when the server is up. Used to confirm the backend works."""
    return {"status": "ok", "service": "qlarity-api", "version": app.version}


# Serve the web UI. Mounted last so /api routes and /docs are matched first.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
