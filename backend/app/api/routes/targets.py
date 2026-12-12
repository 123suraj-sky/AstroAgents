"""List long-cadence targets independently of research submissions."""

from fastapi import APIRouter, BackgroundTasks, Query, Request

from app.schemas.targets import TargetPage
from app.services.targets import TargetIndex

router = APIRouter(tags=["targets"])


@router.get("/api/targets")
def targets(
    request: Request,
    background: BackgroundTasks,
    prefix: str = Query("", pattern=r"^[0-9]{0,9}$"),
    page: int = Query(1, ge=1),
    local: bool = False,
    refresh: bool = False,
) -> TargetPage:
    index: TargetIndex = request.app.state.targets
    return index.browse(prefix, page, local, refresh, background.add_task)
