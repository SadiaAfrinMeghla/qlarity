"""Qlarity API: entry point of the backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, text

from .api import (
    ai,
    analysis,
    clarifications,
    features,
    inputs,
    projects,
    requirement_files,
    scenarios,
    templates,
    test_case_formats,
    test_cases,
    test_plans,
    tools,
)
from .api.blocked import BlockedHTTPError
from .core.config import FRONTEND_DIR
from .db.session import get_session, init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once when the server starts: makes sure the database is ready."""
    init_db()
    yield


app = FastAPI(
    title="Qlarity API",
    version="0.1.0",
    description="Clarity before testing: turns requirements into approved, traceable QA documents.",
    lifespan=lifespan,
)


@app.exception_handler(BlockedHTTPError)
async def blocked_handler(request: Request, error: BlockedHTTPError) -> JSONResponse:
    """A 409 that also says which warnings there are and whether the person can accept them."""
    body = {"detail": error.detail, "warnings": error.warnings, "can_accept": error.can_accept}
    return JSONResponse(body, status_code=error.status_code)


@app.get("/api/health", tags=["Health"], summary="Check that the API and database are running")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    """Returns ok when the server is up and the database answers."""
    session.exec(text("SELECT 1"))
    return {"status": "ok", "service": "qlarity-api", "version": app.version, "database": "ok"}


app.include_router(projects.router)
app.include_router(requirement_files.router)
app.include_router(features.router)
app.include_router(templates.router)
app.include_router(inputs.router)
app.include_router(ai.router)
app.include_router(analysis.router)
app.include_router(clarifications.router)
app.include_router(test_plans.router)
app.include_router(scenarios.router)
app.include_router(test_case_formats.router)
app.include_router(test_cases.router)
app.include_router(tools.router)

# Serve the web UI. Mounted last so /api routes and /docs are matched first.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
