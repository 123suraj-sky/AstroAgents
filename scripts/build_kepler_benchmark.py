"""Materialize the Kepler DR25 development pair and its evaluator labels."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from astropy.timeseries import BoxLeastSquares, LombScargle

from prepare_dataset import prepare_files, sha256_file

ROOT = Path(__file__).resolve().parents[1]
DEFINITION = ROOT / "evaluation" / "benchmarks" / "kepler_dr25" / "definition.json"
DEFAULT_OUTPUT = ROOT / "evaluation" / "generated" / "kepler_dr25"
FIELDS = ("time", "normalized_flux", "normalized_flux_err", "quality", "cadenceno")
QUESTION = (
    "Does the supplied light curve show a periodic transit-like signal? "
    "If supported, estimate its period, transit midpoint, duration, and depth."
)


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def screen(time: np.ndarray, flux: np.ndarray, error: np.ndarray, period: float) -> dict:
    """Measure reference peaks and the neighborhoods of the injection aliases."""
    valid = np.isfinite(error) & (error > 0)
    time, flux, error = time[valid], flux[valid], error[valid]
    if len(time) < 3 or np.ptp(time) <= 0:
        raise ValueError("Insufficient time coverage with finite positive uncertainties")
    resolution = 1.0 / np.ptp(time)
    durations = [0.10, 0.16, 0.24]
    bls = BoxLeastSquares(time, flux, dy=error).autopower(
        durations, minimum_period=1, maximum_period=20, frequency_factor=2, objective="snr"
    )
    frequency, power = LombScargle(time, flux, dy=error).autopower(
        minimum_frequency=1 / 20, maximum_frequency=1
    )
    best = int(np.argmax(bls.power))
    aliases = {}
    for reference in (period / 3, period / 2, period, period * 2, period * 3):
        near_bls = np.abs(1 / bls.period - 1 / reference) <= resolution
        near_ls = np.abs(frequency - 1 / reference) <= resolution
        aliases[str(reference)] = {
            "bls_depth_snr": float(np.max(bls.depth_snr[near_bls])),
            "lomb_scargle_power": float(np.max(power[near_ls])),
        }
    return {
        "cadences": len(time),
        "frequency_resolution_per_day": resolution,
        "bls_period_days": float(bls.period[best]),
        "bls_depth_snr": float(bls.depth_snr[best]),
        "bls_epoch_bkjd": float(bls.transit_time[best]),
        "bls_duration_days": float(bls.duration[best]),
        "bls_fractional_depth": float(bls.depth[best]),
        "lomb_scargle_period_days": float(1 / frequency[np.argmax(power)]),
        "lomb_scargle_power": float(np.max(power)),
        "injection_period_and_aliases": aliases,
    }


def build(output: Path) -> None:
    definition = json.loads(DEFINITION.read_text(encoding="utf-8"))
    source = definition["source"]
    fits_path = DEFINITION.with_name(source["filename"])
    if sha256_file(fits_path) != source["sha256"]:
        raise ValueError("Source FITS checksum differs from the benchmark definition")
    if output.exists():
        raise FileExistsError(f"Benchmark output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=output.parent) as scratch:
        work = Path(scratch)
        prepared = prepare_files([fits_path], work / "prepared.csv")
        preparation = json.loads(prepared.with_suffix(".metadata.json").read_text(encoding="utf-8"))
        product = preparation["inputs"][0]
        if (preparation["target_id"], product["quarter"]) != (source["target_id"], source["quarter"]):
            raise ValueError("FITS target or quarter differs from the benchmark definition")
        if product["time_unit"] != "BJD - 2454833" or product["time_reference"] != 2454833:
            raise ValueError("Unexpected FITS time basis")
        with prepared.open(newline="", encoding="utf-8") as stream:
            baseline = [{field: row[field] for field in FIELDS} for row in csv.DictReader(stream)]
        time = np.array([float(row["time"]) for row in baseline])
        flux = np.array([float(row["normalized_flux"]) for row in baseline])
        error = np.array([float(row["normalized_flux_err"] or "nan") for row in baseline])

        bundle = work / "bundle"
        truth_dir = bundle / "evaluator"
        truth_dir.mkdir(parents=True)
        public_source = {key: source[key] for key in ("target_id", "mission", "release", "quarter",
                                                      "cadence", "time_system")}
        period = next(case["signal"]["period_days"] for case in definition["cases"] if case["signal"])
        for case in definition["cases"]:
            case_id, signal = case["case_id"], case["signal"]
            case_dir = bundle / "inputs" / case_id
            case_dir.mkdir(parents=True)
            case_flux = flux.copy()
            count = 0
            if signal:
                phase = (time - signal["epoch_bkjd"] + period / 2) % period - period / 2
                in_transit = np.abs(phase) < signal["duration_days"] / 2
                case_flux[in_transit] *= 1 - signal["fractional_depth"]
                count = int(in_transit.sum())
                if count == 0:
                    raise ValueError("Injection falls outside the retained cadences")

            curve = case_dir / "light_curve.csv"
            with curve.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
                writer.writeheader()
                for row, value in zip(baseline, case_flux):
                    writer.writerow({**row, "normalized_flux": repr(float(value))})
            write_json(case_dir / "light_curve.metadata.json", preparation)
            write_json(case_dir / "case.json", {
                "case_id": case_id, **public_source, "category": "transit_search",
                "research_question": QUESTION, "light_curve": curve.name,
            })
            write_json(truth_dir / f"{case_id}.json", {
                "case_id": case_id, "split": definition["split"],
                "signal_present": signal is not None,
                "signal_class": signal["class"] if signal else None,
                "expected_parameters": signal,
                "tolerances": definition["tolerances"] if signal else None,
                "provenance": {
                    "source": source, "preparation": preparation,
                    "benchmark_version": definition["version"],
                    "catalog_screen": definition["catalog_screen"],
                    "case_csv_sha256": sha256_file(curve),
                },
                "injected_cadences": count,
                "caveat": (
                    "Local box-shaped signal on real cadence and noise." if signal else
                    "Unmodified normalized baseline. The label describes this controlled experiment."
                ),
                "reference_screen": screen(time, case_flux, error, period),
            })
        bundle.rename(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        output = args.output.expanduser().resolve()
        build(output)
    except (OSError, ValueError) as error:
        print(f"Benchmark build failed: {error}", file=sys.stderr)
        return 1
    print(f"Built benchmark at {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
