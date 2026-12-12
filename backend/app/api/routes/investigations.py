"""Start an investigation and retrieve its persisted state and result."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.agents.data_scientist import TargetUnavailable
from app.database.session import InvestigationStore
from app.schemas.research import (
    DownloadPrompt,
    Failure,
    InvestigationRequest,
    InvestigationStatus,
)
from app.services.datasets import plan
from app.tools.data.light_curve import ScienceError
from app.workflow.state import InvestigationResult

router = APIRouter(prefix="/api/investigations", tags=["investigations"])


class ApiFailure(Exception):
    def __init__(self, http_status: int, failure: Failure) -> None:
        self.http_status = http_status
        self.failure = failure


def require_store(request: Request) -> InvestigationStore:
    store = request.app.state.store
    if store is None:
        raise ApiFailure(
            503,
            Failure(
                stage="request",
                code="data_unavailable",
                retryable=True,
                message="Configure ASTROAGENTS_DATABASE_URL on the server.",
            ),
        )
    return store


def not_found(investigation_id: UUID) -> ApiFailure:
    return ApiFailure(
        404,
        Failure(
            investigation_id=investigation_id,
            stage="request",
            code="investigation_not_found",
            message="Investigation does not exist.",
            retryable=False,
        ),
    )


@router.post(
    "",
    status_code=202,
    response_model=InvestigationStatus,
    responses={
        404: {"model": Failure},
        409: {"model": DownloadPrompt},
        422: {"model": Failure},
        503: {"model": Failure},
    },
)
def start(
    body: InvestigationRequest,
    response: Response,
    request: Request,
    confirm_download: str | None = None,
    store: InvestigationStore = Depends(require_store),
) -> InvestigationStatus | JSONResponse:
    try:
        product = plan(request.app.state.settings, body.target_id, confirm_download)
    except (TargetUnavailable, ScienceError) as exc:
        missing = isinstance(exc, TargetUnavailable)
        raise ApiFailure(
            404 if missing else 503,
            Failure(
                stage="request",
                code="target_not_found" if missing else "data_unavailable",
                message=str(exc),
                retryable=not missing,
            ),
        ) from exc
    if isinstance(product, DownloadPrompt):
        return JSONResponse(product.model_dump(mode="json"), status_code=409)
    status = store.create(body, product)
    response.headers["Location"] = f"/api/investigations/{status.investigation_id}"
    return status


@router.get(
    "/{investigation_id}", responses={404: {"model": Failure}, 503: {"model": Failure}}
)
def get_status(
    investigation_id: UUID, store: InvestigationStore = Depends(require_store)
) -> InvestigationStatus:
    status = store.get_status(investigation_id)
    if status is None:
        raise not_found(investigation_id)
    return status


@router.get(
    "/{investigation_id}/result",
    responses={
        404: {"model": Failure},
        409: {"model": Failure},
        503: {"model": Failure},
    },
)
def get_result(
    investigation_id: UUID, store: InvestigationStore = Depends(require_store)
) -> InvestigationResult:
    state = store.get(investigation_id)
    if state is None:
        raise not_found(investigation_id)
    if state.result is not None:
        return state.result
    raise ApiFailure(
        409,
        state.status.failure
        or Failure(
            investigation_id=investigation_id,
            stage="result",
            code="result_pending",
            message="The investigation has not completed. Check its status or subscribe to progress.",
            retryable=True,
        ),
    )
