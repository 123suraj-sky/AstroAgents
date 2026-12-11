"""Run the deterministic workflow for persisted investigation jobs."""

import logging
from pathlib import Path
from threading import Event

import psycopg
from psycopg import Connection
from pydantic import BaseModel, Field, ValidationError

from app.database.session import InvestigationStore
from app.schemas.reports import Dataset, Product
from app.schemas.research import Failure, InvestigationStatus, Stage, Status
from app.schemas.tools import ToolResults
from app.services.report_service import build_report
from app.tools.analysis.kepler import (
    calculate_periodogram,
    detect_anomalies,
    extract_signal_features,
    run_box_least_squares,
)
from app.tools.data.light_curve import (
    TIME_BASIS,
    LightCurve,
    ScienceError,
    load_light_curve,
)
from app.workflow.state import InvestigationResult

logger = logging.getLogger(__name__)


class PreparationMetadata(BaseModel):
    target_id: str
    preparation_version: int
    method: str
    output_rows: int
    inputs: list[Product] = Field(min_length=1)


class TargetUnavailable(Exception):
    pass


def _load_dataset(root: Path, target_id: str) -> tuple[LightCurve, Dataset]:
    target_dir = root / target_id
    if not target_dir.exists():
        raise TargetUnavailable(
            f"Prepare a Kepler light curve for {target_id} on this server."
        )
    try:
        metadata = PreparationMetadata.model_validate_json(
            (target_dir / "light_curve.metadata.json").read_bytes()
        )
    except (OSError, ValidationError) as error:
        raise ScienceError(
            "data_unavailable", "Provide a valid light_curve.metadata.json sidecar."
        ) from error
    if metadata.target_id != target_id or any(
        product.time_reference != 2454833 for product in metadata.inputs
    ):
        raise ScienceError(
            "data_unavailable",
            "Preparation metadata has the wrong target or time basis.",
        )
    curve = load_light_curve(target_dir / "light_curve.csv")
    if metadata.output_rows != curve.rows_read or curve.rows_read != sum(
        product.rows_retained for product in metadata.inputs
    ):
        raise ScienceError(
            "data_unavailable", "Curve row counts differ from the preparation metadata."
        )
    return curve, Dataset(
        products=metadata.inputs,
        time_basis=TIME_BASIS,
        time_start=float(curve.time[0]),
        time_end=float(curve.time[-1]),
        quality_policy=metadata.method,
        preparation_version=metadata.preparation_version,
        cadences=len(curve.time),
        curve_sha256=curve.source_sha256,
    )


def _run_investigation(
    store: InvestigationStore,
    conn: Connection,
    current: InvestigationStatus,
    root: Path,
) -> None:
    def progress(stage: Stage, message: str) -> None:
        nonlocal current
        current = store.advance(conn, current, Status.RUNNING, stage, message)

    try:
        curve, dataset = _load_dataset(root, current.request.target_id)
        progress("periodogram", "Computing Lomb–Scargle periodogram")
        periodogram = calculate_periodogram(curve)
        progress("transit_search", "Searching for periodic transit-like dips")
        transit = run_box_least_squares(curve)
        progress("anomalies", "Checking for anomalous cadences")
        anomalies = detect_anomalies(curve)
        progress("signal_features", "Extracting folded signal features")
        features = extract_signal_features(curve, transit)
        progress("report", "Assembling the science report")
        tools = ToolResults(
            periodogram=periodogram,
            transit_search=transit,
            anomalies=anomalies,
            signal_features=features,
        )
        result = InvestigationResult(
            report=build_report(current, dataset, tools), tools=tools
        )
    except psycopg.Error:
        raise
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


def run_worker(store: InvestigationStore, root: Path, stopped: Event) -> None:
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
                            _run_investigation(store, conn, current, root)
        except psycopg.Error:
            logger.exception("Investigation worker lost its database connection")
        stopped.wait(1)
