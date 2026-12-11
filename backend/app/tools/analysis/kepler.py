"""Deterministic analysis of one prepared Kepler light curve."""

from dataclasses import dataclass, replace

import astropy  # type: ignore[import-untyped]
import numpy as np
from astropy.timeseries import (  # type: ignore[import-untyped]
    BoxLeastSquares,
    LombScargle,
)

from app.tools.data.light_curve import TIME_BASIS, FloatArray, LightCurve, ScienceError


@dataclass(frozen=True)
class Method:
    name: str
    version: int
    source_sha256: str
    cadences_used: int
    parameters: dict[str, float | tuple[float, ...] | str]
    units: dict[str, str]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Periodogram:
    method: Method
    periods_days: tuple[float, ...]
    powers: tuple[float, ...]
    best_period_days: float
    peak_power: float
    false_alarm_probability: float | None


@dataclass(frozen=True)
class TransitFit:
    period_days: float
    epoch_bkjd: float
    duration_days: float
    fractional_depth: float
    depth_error: float
    depth_snr: float
    sampled_events: int


@dataclass(frozen=True)
class TransitSearch:
    method: Method
    best_fit: TransitFit
    candidate_supported: bool


@dataclass(frozen=True)
class Anomaly:
    time_bkjd: float
    normalized_flux: float
    robust_z: float


@dataclass(frozen=True)
class Anomalies:
    method: Method
    anomalies: tuple[Anomaly, ...]


@dataclass(frozen=True)
class SignalFeatures:
    method: Method
    transit: TransitFit | None
    shape_model: str | None
    second_minus_first_half_flux: float | None


def _weighted_data(curve: LightCurve) -> tuple[FloatArray, FloatArray, FloatArray]:
    valid = np.isfinite(curve.flux_error) & (curve.flux_error > 0)
    if valid.sum() < 10:
        raise ScienceError("insufficient_data", "Need ten cadences with positive finite flux errors")
    time, flux, error = curve.time[valid], curve.flux[valid], curve.flux_error[valid]
    if np.ptp(flux) == 0:
        raise ScienceError("insufficient_data", "Weighted flux is constant")
    return time, flux, error


def _search_bounds(time: FloatArray, minimum: float, maximum: float) -> float:
    if not np.isfinite([minimum, maximum]).all() or not 0 < minimum < maximum:
        raise ScienceError("invalid_request", "Period limits must be finite, positive, and ordered")
    span = float(np.ptp(time))
    maximum = min(maximum, span / 2)
    if maximum <= minimum:
        raise ScienceError("insufficient_data", "Observing span must cover two minimum periods")
    if span / minimum > 20_000:
        raise ScienceError("invalid_request", "Minimum period is too short for the observing span")
    return maximum


def _weight_warnings(curve: LightCurve, time: FloatArray) -> tuple[str, ...]:
    if len(time) < len(curve.time):
        return ("Excluded cadences with missing or nonpositive flux uncertainties.",)
    return ()


def calculate_periodogram(
    curve: LightCurve, *, min_period_days: float = 1.0, max_period_days: float = 20.0
) -> Periodogram:
    """Compute a weighted, floating-mean Lomb–Scargle periodogram."""
    time, flux, error = _weighted_data(curve)
    maximum = _search_bounds(time, min_period_days, max_period_days)
    model = LombScargle(time, flux, dy=error)
    bounds = {"minimum_frequency": 1 / maximum, "maximum_frequency": 1 / min_period_days}
    frequency, power = model.autopower(**bounds)
    if not np.isfinite(power).all():
        raise ScienceError("analysis_failed", "Lomb–Scargle produced nonfinite power")
    peak = int(np.argmax(power))
    probability = float(model.false_alarm_probability(power[peak], method="naive", **bounds))
    method = Method(
        "weighted_lomb_scargle", 1, curve.source_sha256, len(time),
        {"min_period_days": min_period_days, "max_period_days": maximum,
         "astropy": astropy.__version__, "samples_per_peak": 5.0, "false_alarm_method": "naive"},
        {"periods_days": "day", "best_period_days": "day", "powers": "dimensionless",
         "peak_power": "dimensionless", "false_alarm_probability": "probability"},
        (*_weight_warnings(curve, time),
         "Approximate false-alarm probability assumes independent errors and estimates trial frequencies.",
         "The strongest peak may be a harmonic or an observing-window alias."),
    )
    return Periodogram(
        method, tuple((1 / frequency).tolist()), tuple(power.tolist()),
        float(1 / frequency[peak]), float(power[peak]),
        probability if 0 <= probability <= 1 else None,
    )


def _event_phase(time: FloatArray, fit: TransitFit) -> tuple[FloatArray, FloatArray]:
    offset = time - fit.epoch_bkjd
    cycle = np.floor(offset / fit.period_days + 0.5)
    return cycle, offset - cycle * fit.period_days


def run_box_least_squares(
    curve: LightCurve,
    *,
    min_period_days: float = 1.0,
    max_period_days: float = 20.0,
    durations_days: tuple[float, ...] = (0.10, 0.16, 0.24),
    min_depth_snr: float = 8.0,
) -> TransitSearch:
    """Search for repeating flux dips and apply a provisional candidate screen."""
    time, flux, error = _weighted_data(curve)
    maximum = _search_bounds(time, min_period_days, max_period_days)
    if (not 1 <= len(durations_days) <= 16 or not np.isfinite(durations_days).all()
            or not all(0 < duration < min_period_days for duration in durations_days)
            or not np.isfinite(min_depth_snr) or min_depth_snr <= 0):
        raise ScienceError("invalid_request", "Invalid transit durations or depth SNR threshold")
    n_periods = (1 / min_period_days - 1 / maximum) * np.ptp(time)**2 / (2 * min(durations_days))
    if n_periods > 250_000 or maximum / min(durations_days) > 1_000:
        raise ScienceError("invalid_request", "BLS grid is too large; narrow the search range")
    result = BoxLeastSquares(time, flux, dy=error).autopower(
        durations_days, minimum_period=min_period_days, maximum_period=maximum,
        frequency_factor=2, objective="snr",
    )
    valid = (np.isfinite(result.depth_snr) & np.isfinite(result.depth)
             & np.isfinite(result.depth_err) & (result.depth > 0) & (result.depth_err > 0))
    if not np.any(valid):
        raise ScienceError("analysis_failed", "BLS did not return a finite, positive dip fit")
    index = int(np.argmax(np.where(valid, result.depth_snr, -np.inf)))
    period = float(result.period[index])
    epoch = float(time[0] + (result.transit_time[index] - time[0]) % period)
    duration = float(result.duration[index])
    fit = TransitFit(period, epoch, duration, float(result.depth[index]),
                     float(result.depth_err[index]), float(result.depth_snr[index]),
                     0)
    cycle, phase = _event_phase(time, fit)
    _, counts = np.unique(cycle[np.abs(phase) < duration / 2], return_counts=True)
    sampled_events = int(np.count_nonzero(counts >= 2))
    fit = replace(fit, sampled_events=sampled_events)
    method = Method(
        "weighted_box_least_squares", 1, curve.source_sha256, len(time),
        {"min_period_days": min_period_days, "max_period_days": maximum,
         "durations_days": durations_days, "min_depth_snr": min_depth_snr,
         "min_sampled_events": 3.0, "min_cadences_per_event": 2.0,
         "frequency_factor": 2.0, "oversample": 10.0, "astropy": astropy.__version__},
        {"period_days": "day", "epoch_bkjd": TIME_BASIS, "duration_days": "day",
         "fractional_depth": "normalized flux", "depth_error": "normalized flux",
         "depth_snr": "dimensionless", "sampled_events": "count"},
        (*_weight_warnings(curve, time),
         "Depth error is conditional on the selected box and independent flux errors.",
         "Candidate criteria are provisional. Depth SNR is a fitted statistic."),
    )
    return TransitSearch(method, fit, fit.depth_snr >= min_depth_snr and sampled_events >= 3)


def detect_anomalies(curve: LightCurve, *, threshold: float = 6.0) -> Anomalies:
    """Flag individual bright or faint cadences using median absolute deviation."""
    if not np.isfinite(threshold) or threshold <= 0:
        raise ScienceError("invalid_request", "Anomaly threshold must be finite and positive")
    residual = curve.flux - np.median(curve.flux)
    scale = float(1.4826 * np.median(np.abs(residual)))
    warnings: tuple[str, ...] = ("Cadence flags can reflect real variability or instrumental effects.",)
    points: tuple[Anomaly, ...] = ()
    if scale > 0:
        z = residual / scale
        points = tuple(
            Anomaly(float(curve.time[i]), float(curve.flux[i]), float(z[i]))
            for i in np.flatnonzero(np.abs(z) >= threshold)
        )
    else:
        warnings += ("Median absolute deviation is zero; outlier scoring abstained.",)
    return Anomalies(Method(
        "median_absolute_deviation", 1, curve.source_sha256, len(curve.time),
        {"threshold": threshold, "scale_factor": 1.4826},
        {"time_bkjd": TIME_BASIS, "normalized_flux": "normalized flux", "robust_z": "dimensionless"},
        warnings,
    ), points)


def extract_signal_features(curve: LightCurve, search: TransitSearch) -> SignalFeatures:
    """Summarize supported box fits and measure a phase-folded symmetry proxy."""
    if curve.source_sha256 != search.method.source_sha256:
        raise ScienceError("invalid_request", "Transit fit belongs to a different light curve")
    fit = search.best_fit if search.candidate_supported else None
    time, flux, _ = _weighted_data(curve)
    difference = None
    warnings = search.method.warnings
    if fit is None:
        warnings += ("Transit features abstained because the candidate screen did not pass.",)
    else:
        _, phase = _event_phase(time, fit)
        inside = np.abs(phase) < fit.duration_days / 2
        before, after = flux[inside & (phase < 0)], flux[inside & (phase >= 0)]
        if len(before) >= 2 and len(after) >= 2:
            difference = float(np.median(after) - np.median(before))
        else:
            warnings += ("Insufficient samples in both halves to measure folded asymmetry.",)
    method = Method(
        "folded_transit_features", 1, curve.source_sha256, len(time),
        {"fit_method": search.method.name, "fit_version": float(search.method.version)},
        {**search.method.units, "second_minus_first_half_flux": "normalized flux"}, warnings,
    )
    return SignalFeatures(method, fit, "box" if fit else None, difference)


ODD_EVEN_DIFFERENCE_SCREEN = 3.0


@dataclass(frozen=True)
class OddEvenDepth:
    method: Method
    odd_events: int
    even_events: int
    even_minus_odd_depth: float | None
    difference_error: float | None
    absolute_difference_snr: float | None


def compare_odd_even_depth(curve: LightCurve, search: TransitSearch) -> OddEvenDepth:
    """Compare alternating in-transit depths at the fixed BLS ephemeris."""
    if not search.candidate_supported or curve.source_sha256 != search.method.source_sha256:
        raise ScienceError("invalid_request", "Odd-even analysis requires a supported fit to this curve")
    time, flux, error = _weighted_data(curve)
    fit = search.best_fit
    cycle, phase = _event_phase(time, fit)
    in_transit = np.abs(phase) < fit.duration_days / 2
    events, counts = np.unique(cycle[in_transit], return_counts=True)
    sampled = events[counts >= 2]
    # The fitted reference midpoint is event one, even when the first window has no data.
    odd_cycles = sampled[sampled % 2 == 0]
    even_cycles = sampled[sampled % 2 == 1]
    odd = in_transit & np.isin(cycle, odd_cycles)
    even = in_transit & np.isin(cycle, even_cycles)
    warnings: tuple[str, ...] = (
        "The statistic assumes independent flux errors and a shared baseline.",
        "Depth agreement alone cannot rule out eclipsing binaries or systematics.",
    )
    difference = uncertainty = snr = None
    if len(odd_cycles) >= 2 and len(even_cycles) >= 2:
        weights = 1 / np.square(error[odd | even])
        selected_flux = flux[odd | even]
        odd_group = odd[odd | even]
        odd_weights, even_weights = weights[odd_group], weights[~odd_group]
        difference = float(
            np.average(selected_flux[odd_group], weights=odd_weights)
            - np.average(selected_flux[~odd_group], weights=even_weights)
        )
        uncertainty = float(np.sqrt(1 / odd_weights.sum() + 1 / even_weights.sum()))
        if uncertainty <= 0 or not np.isfinite([difference, uncertainty]).all():
            raise ScienceError("analysis_failed", "Odd-even comparison produced invalid values")
        snr = abs(difference) / uncertainty
        if not np.isfinite(snr):
            raise ScienceError("analysis_failed", "Odd-even comparison produced nonfinite SNR")
    else:
        warnings += ("Need two sampled windows in each parity group; comparison abstained.",)
    method = Method(
        "weighted_odd_even_depth", 1, curve.source_sha256, int((odd | even).sum()),
        {"period_days": fit.period_days, "epoch_bkjd": fit.epoch_bkjd,
         "duration_days": fit.duration_days, "minimum_events_per_group": 2.0,
         "minimum_cadences_per_event": 2.0, "provisional_difference_snr": ODD_EVEN_DIFFERENCE_SCREEN},
        {"odd_events": "count", "even_events": "count",
         "even_minus_odd_depth": "normalized flux", "difference_error": "normalized flux",
         "absolute_difference_snr": "dimensionless"},
        (*_weight_warnings(curve, time), *warnings),
    )
    return OddEvenDepth(method, len(odd_cycles), len(even_cycles), difference, uncertainty, snr)
