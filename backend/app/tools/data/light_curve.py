"""Load normalized Kepler CSV products from the preparation pipeline."""

import csv
import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
TIME_BASIS = "BJD_TDB - 2454833"


class ScienceError(Exception):
    """Typed failure suitable for mapping to an investigation error."""

    def __init__(
        self,
        code: Literal["invalid_request", "data_unavailable", "insufficient_data", "analysis_failed"],
        message: str,
    ) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LightCurve:
    """Sorted, finite, zero-quality cadences with fractional normalized flux."""

    time: FloatArray
    flux: FloatArray
    flux_error: FloatArray
    source_sha256: str
    rows_read: int


def load_light_curve(path: Path) -> LightCurve:
    """Read only the supplied prepared CSV, including prepared benchmark inputs."""
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ScienceError("data_unavailable", f"Cannot read light curve: {path.name}") from error

    required = {"time", "normalized_flux", "normalized_flux_err", "quality"}
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("Missing required columns")
        rows = [
            (
                float(row["time"] or "nan"),
                float(row["normalized_flux"] or "nan"),
                float(row["normalized_flux_err"] or "nan"),
                int(row["quality"]),
            )
            for row in reader
        ]
    except (ValueError, TypeError, csv.Error) as error:
        raise ScienceError("invalid_request", "Expected a prepared Kepler light-curve CSV") from error

    time, flux, flux_error, quality = np.asarray(rows, dtype=float).reshape(-1, 4).T
    keep = np.isfinite(time) & np.isfinite(flux) & (quality == 0)
    order = np.argsort(time[keep], kind="stable")
    time, flux, flux_error = (column[keep][order] for column in (time, flux, flux_error))
    if len(np.unique(time)) < 10:
        raise ScienceError("insufficient_data", "Need at least ten distinct usable cadences")
    if np.any(np.diff(time) == 0):
        raise ScienceError("invalid_request", "Duplicate observing times in prepared light curve")
    for column in (time, flux, flux_error):
        column.setflags(write=False)
    return LightCurve(time, flux, flux_error, hashlib.sha256(data).hexdigest(), len(rows))
