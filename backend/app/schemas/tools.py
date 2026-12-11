"""Serialization contract for the deterministic tool outputs."""

from pydantic import BaseModel, ConfigDict

from app.tools.analysis.kepler import (
    Anomalies,
    OddEvenDepth,
    Periodogram,
    SignalFeatures,
    TransitSearch,
)


class LightCurveSeries(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    source_sha256: str
    time_bkjd: list[float]
    normalized_flux: list[float]


class ToolResults(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    periodogram: Periodogram
    transit_search: TransitSearch
    anomalies: Anomalies
    signal_features: SignalFeatures
    odd_even_depth: OddEvenDepth | None = None
    light_curve: LightCurveSeries | None = None
