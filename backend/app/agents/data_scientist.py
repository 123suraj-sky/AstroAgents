"""Measure one prepared light curve with the data scientist's scoped tools."""

from pathlib import Path
from typing import Callable, Protocol, TypeVar

from pydantic import BaseModel, Field, ValidationError

from app.schemas.events import ToolName
from app.schemas.reports import Dataset, Product
from app.schemas.research import Stage
from app.schemas.tools import LightCurveSeries, ToolResults
from app.tools.analysis.kepler import (
    calculate_periodogram,
    compare_odd_even_depth,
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

T = TypeVar("T")


class ScienceToolRunner(Protocol):
    def __call__(
        self,
        name: ToolName,
        stage: Stage,
        result_reference: str,
        action: Callable[[], T],
        /,
    ) -> T: ...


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


def analyze(
    root: Path,
    target_id: str,
    execute: ScienceToolRunner,
) -> tuple[LightCurve, Dataset, ToolResults]:
    curve, dataset = execute(
        "load_light_curve",
        "load_data",
        "#/report/dataset",
        lambda: _load_dataset(root, target_id),
    )
    periodogram = execute(
        "calculate_periodogram",
        "periodogram",
        "#/tools/periodogram",
        lambda: calculate_periodogram(curve),
    )
    transit = execute(
        "run_box_least_squares",
        "transit_search",
        "#/tools/transit_search",
        lambda: run_box_least_squares(curve),
    )
    anomalies = execute(
        "detect_anomalies",
        "anomalies",
        "#/tools/anomalies",
        lambda: detect_anomalies(curve),
    )
    features = execute(
        "extract_signal_features",
        "signal_features",
        "#/tools/signal_features",
        lambda: extract_signal_features(curve, transit),
    )
    return (
        curve,
        dataset,
        ToolResults(
            periodogram=periodogram,
            transit_search=transit,
            anomalies=anomalies,
            signal_features=features,
            light_curve=LightCurveSeries(
                source_sha256=curve.source_sha256,
                time_bkjd=curve.time.tolist(),
                normalized_flux=curve.flux.tolist(),
            ),
        ),
    )


def reanalyze(
    curve: LightCurve, tools: ToolResults, execute: ScienceToolRunner
) -> ToolResults:
    diagnostic = execute(
        "compare_odd_even_depth",
        "reanalysis",
        "#/tools/odd_even_depth",
        lambda: compare_odd_even_depth(curve, tools.transit_search),
    )
    return tools.model_copy(update={"odd_even_depth": diagnostic})
