"""Requirement analysis endpoints: /api/projects/{project_id}/analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session

from ..ai import base
from ..ai.factory import get_provider
from ..db.session import get_session
from ..schemas.analysis import AnalysisRead, AnalysisRequest
from ..services import analysis as service
from ..services.features import FeatureNotFoundError
from ..services.projects import ProjectNotFoundError
from ..services.templates import TemplateNotFoundError
from .ai import ai_error

router = APIRouter(prefix="/api/projects/{project_id}/analysis", tags=["Requirement analysis"])

DbId = Annotated[int, Path(ge=1, le=2**63 - 1)]  # SQLite's largest id


@router.post(
    "",
    response_model=AnalysisRead,
    status_code=status.HTTP_201_CREATED,
    summary="Run the Requirement Analysis Agent",
    responses={
        404: {"description": "Project not found"},
        422: {"description": "No readable text, too much, or an unknown feature or template"},
        429: {"description": "AI quota used up"},
        502: {"description": "AI rejected the key or gave a bad answer"},
        503: {"description": "AI not configured, busy or unreachable"},
    },
)
def run_analysis(project_id: DbId, request: AnalysisRequest | None = None, session: Session = Depends(get_session)):
    """Reads the Ready files plus any pasted text, and asks the AI. Uses one request from your quota.

    `feature_ids` limits it to those features: only their files are read and only their requirements change.
    """
    pasted = request.pasted_text if request else ""
    feature_ids = request.feature_ids if request else []
    template_id = request.template_id if request else None
    notes = request.notes if request else ""
    try:
        provider = get_provider()
        return service.run_analysis(session, project_id, provider, pasted, feature_ids, template_id, notes)
    except ProjectNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
    except TemplateNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="That template does not exist.")
    except FeatureNotFoundError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="One of the features does not exist.")
    except service.AnalysisInputError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))
    except base.AIError as error:
        raise ai_error(error)


@router.get(
    "",
    response_model=AnalysisRead,
    summary="Get the latest analysis",
    responses={404: {"description": "Project not found, or not analysed yet"}},
)
def latest_analysis(project_id: DbId, session: Session = Depends(get_session)):
    try:
        return service.get_latest(session, project_id)
    except ProjectNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Project not found.")
    except service.NoAnalysisError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="This project has not been analysed yet.")
