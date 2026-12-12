"""Run the LangGraph workflow for persisted investigation jobs."""

import logging
from threading import Event

import psycopg
from psycopg import Connection

from app.agents.data_scientist import TargetUnavailable
from app.config.settings import Settings
from app.database.session import InvestigationStore
from app.guardrails.scientific_claims import ScientificValidationError
from app.schemas.events import WorkflowTrace
from app.schemas.research import Failure, InvestigationStatus, Stage, Status
from app.services.datasets import resolve
from app.tools.data.light_curve import ScienceError
from app.workflow.graph import run_investigation

logger = logging.getLogger(__name__)


def _run_investigation(
    store: InvestigationStore,
    conn: Connection,
    current: InvestigationStatus,
    settings: Settings,
) -> None:
    def progress(stage: Stage, message: str, trace: WorkflowTrace) -> None:
        nonlocal current
        current = store.advance(
            conn, current, Status.RUNNING, stage, message, workflow=trace
        )

    def notify(stage: Stage, message: str) -> None:
        nonlocal current
        current = store.advance(conn, current, Status.RUNNING, stage, message)

    try:
        root = resolve(settings, current.request.target_id, current.download, notify)
        result = run_investigation(current, root, progress)
    except psycopg.Error:
        raise
    except ScientificValidationError as error:
        failure = Failure(
            investigation_id=current.investigation_id,
            stage=current.stage,
            code="analysis_failed",
            message=f"Scientific validation blocked the result. {error}",
            retryable=False,
        )
        store.advance(
            conn,
            current,
            Status.FAILED,
            current.stage,
            failure.message,
            failure=failure,
        )
    except (ScienceError, TargetUnavailable) as error:
        code = (
            "target_not_found" if isinstance(error, TargetUnavailable) else error.code
        )
        failure = Failure(
            investigation_id=current.investigation_id,
            stage=current.stage,
            code=code,
            message=str(error),
            retryable=code == "data_unavailable",
        )
        store.advance(
            conn,
            current,
            Status.FAILED,
            current.stage,
            failure.message,
            failure=failure,
        )
    except Exception:
        logger.exception(
            "Unexpected investigation failure for %s", current.investigation_id
        )
        failure = Failure(
            investigation_id=current.investigation_id,
            stage=current.stage,
            code="analysis_failed",
            message="Analysis failed unexpectedly. Check the server logs for the investigation ID.",
            retryable=False,
        )
        store.advance(
            conn,
            current,
            Status.FAILED,
            current.stage,
            failure.message,
            failure=failure,
        )
    else:
        store.advance(
            conn,
            current,
            Status.COMPLETED,
            "completed",
            "Report and tool results available",
            result=result,
        )


def run_worker(store: InvestigationStore, settings: Settings, stopped: Event) -> None:
    """Use a session advisory lock to elect one worker and recover after interruption."""
    while not stopped.is_set():
        try:
            with store.connect() as conn:
                lock = conn.execute("SELECT pg_try_advisory_lock(41940203)").fetchone()
                if lock and lock[0]:
                    store.recover_interrupted(conn)
                    while not stopped.is_set():
                        current = store.claim(conn)
                        if current is None:
                            stopped.wait(0.2)
                        else:
                            _run_investigation(store, conn, current, settings)
        except psycopg.Error:
            logger.exception("Investigation worker lost its database connection")
        stopped.wait(1)
