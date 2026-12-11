"""Regression coverage for the Kepler science tools and development pair."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from app.tools.analysis.kepler import (
    calculate_periodogram,
    detect_anomalies,
    extract_signal_features,
    run_box_least_squares,
)
from app.tools.data.light_curve import ScienceError, load_light_curve

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def benchmark(tmp_path_factory):
    output = tmp_path_factory.mktemp("benchmark") / "pair"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_kepler_benchmark.py"), "--output", str(output)],
        check=True,
    )
    return output


@pytest.mark.parametrize("case_id", ["KDR25-001", "KDR25-002"])
def test_development_pair(benchmark, case_id):
    path = benchmark / "inputs" / case_id / "light_curve.csv"
    command = [sys.executable, "-m", "app.tools.analysis", str(path)]
    raw = subprocess.check_output(command, cwd=ROOT / "backend")
    assert subprocess.check_output(command, cwd=ROOT / "backend") == raw
    run = json.loads(raw)
    truth = json.loads((benchmark / "evaluator" / f"{case_id}.json").read_text(encoding="utf-8"))

    assert run["input"]["sha256"] == truth["provenance"]["case_csv_sha256"]
    assert run["input"]["rows_retained"] == 4309
    periodogram = run["periodogram"]
    assert 0 <= periodogram["false_alarm_probability"] <= 1
    reference = truth["reference_screen"]
    assert periodogram["best_period_days"] == pytest.approx(reference["lomb_scargle_period_days"])
    assert periodogram["peak_power"] == pytest.approx(reference["lomb_scargle_power"], rel=0.02)
    assert all(abs(point["robust_z"]) >= 6 for point in run["anomalies"]["anomalies"])

    search = run["transit_search"]
    features = run["signal_features"]
    assert search["candidate_supported"] is truth["signal_present"]
    if not truth["signal_present"]:
        assert features["transit"] is None
        assert features["second_minus_first_half_flux"] is None
        return

    fit = search["best_fit"]
    expected, limits = truth["expected_parameters"], truth["tolerances"]
    period = expected["period_days"]
    assert abs(fit["period_days"] - period) / period <= limits["relative_period"]
    epoch_offset = (fit["epoch_bkjd"] - expected["epoch_bkjd"] + period / 2) % period - period / 2
    assert abs(epoch_offset) <= limits["epoch_days"]
    for key in ("duration_days", "fractional_depth"):
        assert abs(fit[key] - expected[key]) <= limits[key]
    assert fit["sampled_events"] >= 3
    assert fit["depth_error"] > 0
    assert features["transit"] == fit
    assert features["shape_model"] == "box"
    assert abs(features["second_minus_first_half_flux"]) < limits["fractional_depth"]

    # This box injection has no independent anomaly labels. Check that most extreme
    # faint flags fall in the injected windows, and verify outliers separately below.
    faint = [point["time_bkjd"] for point in run["anomalies"]["anomalies"] if point["robust_z"] < 0]
    phase = (np.asarray(faint) - expected["epoch_bkjd"] + period / 2) % period - period / 2
    assert len(faint) > 0
    assert np.mean(np.abs(phase) < expected["duration_days"] / 2) > 0.9


def test_period_outliers_and_quality_filter(tmp_path):
    time = np.arange(0, 50, 0.1)
    flux = 1 + 0.01 * np.sin(2 * np.pi * time / 4.0)
    flux[[32, 123]] = [0.8, 1.2]
    path = tmp_path / "curve.csv"
    rows = [f"{t},{f},0.001,0" for t, f in zip(time, flux)]
    path.write_text(
        "time,normalized_flux,normalized_flux_err,quality\n"
        + "\n".join([*rows, "55,1.5,0.001,1", "56,,0.001,0"]),
        encoding="utf-8",
    )
    curve = load_light_curve(path)
    assert curve.rows_read == len(time) + 2
    assert len(curve.time) == len(time)
    assert calculate_periodogram(curve).best_period_days == pytest.approx(4.0, rel=0.01)
    points = detect_anomalies(curve).anomalies
    assert [point.time_bkjd for point in points] == [time[32], time[123]]
    assert points[0].robust_z < 0 < points[1].robust_z

    with pytest.raises(ScienceError, match="ordered") as failure:
        run_box_least_squares(curve, min_period_days=21)
    assert failure.value.code == "invalid_request"
    search = run_box_least_squares(curve)
    with pytest.raises(ScienceError, match="different light curve"):
        extract_signal_features(load_light_curve_after_change(path), search)


def load_light_curve_after_change(path):
    # Change the input bytes without changing the observation values.
    with path.open("a", encoding="utf-8") as stream:
        stream.write("\n")
    return load_light_curve(path)


def test_empty_curve_is_typed_failure(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("time,normalized_flux,normalized_flux_err,quality\n", encoding="utf-8")
    with pytest.raises(ScienceError, match="ten distinct") as failure:
        load_light_curve(path)
    assert failure.value.code == "insufficient_data"
