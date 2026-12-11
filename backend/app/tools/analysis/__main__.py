"""Run the Milestone 1 tools on one prepared Kepler curve."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from app.tools.analysis.kepler import (
    calculate_periodogram,
    detect_anomalies,
    extract_signal_features,
    run_box_least_squares,
)
from app.tools.data.light_curve import ScienceError, load_light_curve


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("light_curve", type=Path)
    args = parser.parse_args()
    try:
        curve = load_light_curve(args.light_curve)
        transit = run_box_least_squares(curve)
        results = {
            "input": {
                "sha256": curve.source_sha256,
                "rows_read": curve.rows_read,
                "rows_retained": len(curve.time),
            },
            "periodogram": asdict(calculate_periodogram(curve)),
            "transit_search": asdict(transit),
            "anomalies": asdict(detect_anomalies(curve)),
            "signal_features": asdict(extract_signal_features(curve, transit)),
        }
        print(json.dumps(results, allow_nan=False))
    except ScienceError as error:
        print(json.dumps({"error": {"code": error.code, "message": str(error)}}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
