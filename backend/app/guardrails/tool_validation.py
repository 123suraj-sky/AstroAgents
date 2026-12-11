"""Guardrails for deterministic tool outputs and their numerical provenance."""

import math

from app.guardrails.scientific_claims import ScientificValidationError
from app.schemas.reports import Dataset
from app.schemas.tools import ToolResults


def validate_tool_results(dataset: Dataset, tools: ToolResults) -> None:
    curve = tools.light_curve
    if curve is not None and (
        curve.source_sha256 != dataset.curve_sha256
        or not curve.time_bkjd
        or len(curve.time_bkjd) != len(curve.normalized_flux)
        or len(curve.time_bkjd) != dataset.cadences
        or curve.time_bkjd[0] != dataset.time_start
        or curve.time_bkjd[-1] != dataset.time_end
        or any(left > right for left, right in zip(curve.time_bkjd, curve.time_bkjd[1:]))
    ):
        raise ScientificValidationError("Plot series does not match the analyzed light curve")

    periodogram, transit, anomalies, features, diagnostic = (
        tools.periodogram,
        tools.transit_search,
        tools.anomalies,
        tools.signal_features,
        tools.odd_even_depth,
    )
    for tool in (periodogram, transit, anomalies, features, diagnostic):
        if tool is not None and (
            tool.method.source_sha256 != dataset.curve_sha256
            or not 0 <= tool.method.cadences_used <= dataset.cadences
        ):
            raise ScientificValidationError(
                "Science tool metadata does not match the input dataset"
            )

    periods, powers = periodogram.periods_days, periodogram.powers
    if not periods or len(periods) != len(powers):
        raise ScientificValidationError("Periodogram grid and power lengths differ")
    if not all(math.isfinite(period) and period > 0 for period in periods):
        raise ScientificValidationError("Periodogram period grid is invalid")
    if not all(math.isfinite(power) for power in powers):
        raise ScientificValidationError("Periodogram contains nonfinite power")
    peak = max(range(len(powers)), key=powers.__getitem__)
    if (periods[peak], powers[peak]) != (
        periodogram.best_period_days,
        periodogram.peak_power,
    ):
        raise ScientificValidationError("Periodogram peak does not match its grid")
    fap = periodogram.false_alarm_probability
    if fap is not None and not 0 <= fap <= 1:
        raise ScientificValidationError(
            "Periodogram false-alarm probability is outside the unit interval"
        )

    fit = transit.best_fit
    if not all(
        math.isfinite(value)
        for value in (
            fit.period_days,
            fit.epoch_bkjd,
            fit.duration_days,
            fit.fractional_depth,
            fit.depth_error,
            fit.depth_snr,
        )
    ) or not (
        0 < fit.duration_days < fit.period_days
        and fit.fractional_depth > 0
        and fit.depth_error > 0
        and fit.sampled_events >= 0
        and dataset.time_start <= fit.epoch_bkjd <= dataset.time_end
        and math.isclose(
            fit.depth_snr, fit.fractional_depth / fit.depth_error, rel_tol=1e-9
        )
    ):
        raise ScientificValidationError("BLS fit fails range or depth SNR validation")
    threshold = transit.method.parameters.get("min_depth_snr")
    events_required = transit.method.parameters.get("min_sampled_events")
    if not (
        isinstance(threshold, (int, float))
        and math.isfinite(threshold)
        and threshold > 0
        and isinstance(events_required, (int, float))
        and events_required >= 3
        and transit.candidate_supported
        == (fit.depth_snr >= threshold and fit.sampled_events >= events_required)
    ):
        raise ScientificValidationError(
            "BLS candidate screen does not match its fitted measurements"
        )
    if features.transit != (fit if transit.candidate_supported else None):
        raise ScientificValidationError(
            "Signal features do not match the validated BLS candidate"
        )
    if features.second_minus_first_half_flux is not None and (
        features.transit is None
        or not math.isfinite(features.second_minus_first_half_flux)
    ):
        raise ScientificValidationError(
            "Folded flux symmetry requires a finite result from a supported fit"
        )

    anomaly_threshold = anomalies.method.parameters.get("threshold")
    if not isinstance(anomaly_threshold, (int, float)) or not (
        math.isfinite(anomaly_threshold) and anomaly_threshold > 0
    ):
        raise ScientificValidationError("Anomaly threshold must be finite and positive")
    for point in anomalies.anomalies:
        if not (
            dataset.time_start <= point.time_bkjd <= dataset.time_end
            and math.isfinite(point.normalized_flux)
            and math.isfinite(point.robust_z)
            and abs(point.robust_z) >= anomaly_threshold
        ):
            raise ScientificValidationError(
                "Anomaly flag violates its source coverage or threshold"
            )

    if diagnostic is not None:
        values = (
            diagnostic.even_minus_odd_depth,
            diagnostic.difference_error,
            diagnostic.absolute_difference_snr,
        )
        difference, uncertainty, snr = values
        expected_ephemeris = (fit.period_days, fit.epoch_bkjd, fit.duration_days)
        ephemeris = tuple(
            diagnostic.method.parameters.get(name)
            for name in (
                "period_days",
                "epoch_bkjd",
                "duration_days",
            )
        )
        if (
            not transit.candidate_supported
            or ephemeris != expected_ephemeris
            or min(diagnostic.odd_events, diagnostic.even_events) < 0
        ):
            raise ScientificValidationError(
                "Odd-even analysis does not match the supported BLS fit"
            )
        enough_events = min(diagnostic.odd_events, diagnostic.even_events) >= 2
        if difference is None or uncertainty is None or snr is None:
            if enough_events or not all(value is None for value in values):
                raise ScientificValidationError(
                    "Odd-even abstention does not match event coverage"
                )
        elif not (
            enough_events
            and all(math.isfinite(value) for value in (difference, uncertainty, snr))
            and uncertainty > 0
            and math.isclose(snr, abs(difference) / uncertainty, rel_tol=1e-9)
        ):
            raise ScientificValidationError(
                "Odd-even result fails uncertainty or coverage validation"
            )
