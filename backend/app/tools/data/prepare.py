"""Clean one KIC's downloaded Kepler light curves into a normalized CSV."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from astropy.io import fits  # type: ignore[import-untyped]

OUTPUT_FIELDS = (
    "time",
    "pdcsap_flux",
    "normalized_flux",
    "pdcsap_flux_err",
    "normalized_flux_err",
    "quality",
    "cadenceno",
    "quarter",
    "source_file",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _column(data: Any, name: str, filename: str) -> np.ndarray:
    if name not in data.names:
        raise ValueError(f"{filename} is missing required FITS column {name}")
    return np.asarray(data[name])


def _number_or_none(value: Any) -> float | None:
    result = float(value)
    return result if math.isfinite(result) else None


def _format_optional(value: float | int | None) -> str:
    return "" if value is None else str(value)


def prepare_files(
    input_files: list[Path], output_csv: Path, force: bool = False
) -> Path:
    """Filter invalid/flagged cadences and normalize flux per FITS product.

    Only finite TIME/PDCSAP_FLUX rows with SAP_QUALITY == 0 are retained.
    Each product is divided by its own valid-flux median; raw FITS files remain
    untouched. A JSON sidecar records row counts, units, and source checksums.
    """
    if not input_files:
        raise ValueError("Provide at least one Kepler long-cadence FITS file")

    input_files = [path.expanduser().resolve() for path in input_files]
    for input_path in input_files:
        if not input_path.is_file():
            raise FileNotFoundError(f"Input FITS file does not exist: {input_path}")

    output_csv = output_csv.expanduser().resolve()
    metadata_path = output_csv.with_suffix(".metadata.json")
    if not force and (output_csv.exists() or metadata_path.exists()):
        raise FileExistsError(
            f"Output already exists: {output_csv} or {metadata_path}; pass --force to replace it"
        )

    rows: list[dict[str, str]] = []
    input_summaries: list[dict[str, Any]] = []
    target_ids: set[int] = set()

    for input_path in input_files:
        with fits.open(input_path, memmap=False) as hdus:
            if "LIGHTCURVE" not in hdus:
                raise ValueError(f"{input_path.name} has no LIGHTCURVE extension")

            table_hdu = hdus["LIGHTCURVE"]
            data = table_hdu.data
            time = _column(data, "TIME", input_path.name).astype(float)
            flux = _column(data, "PDCSAP_FLUX", input_path.name).astype(float)
            flux_error = _column(data, "PDCSAP_FLUX_ERR", input_path.name).astype(float)
            quality = _column(data, "SAP_QUALITY", input_path.name)
            cadence = _column(data, "CADENCENO", input_path.name)

            primary_header = hdus[0].header
            header = table_hdu.header
            target_id_value = primary_header.get("KEPLERID", header.get("KEPLERID"))
            if target_id_value is None:
                raise ValueError(
                    f"{input_path.name} has no KEPLERID header; cannot verify target identity"
                )
            target_ids.add(int(target_id_value))

            finite_flux = np.isfinite(time) & np.isfinite(flux)
            quality_ok = quality == 0
            keep = finite_flux & quality_ok
            if not np.any(keep):
                raise ValueError(
                    f"{input_path.name} has no finite, zero-quality PDCSAP rows"
                )

            median_flux = float(np.median(flux[keep]))
            if not math.isfinite(median_flux) or median_flux == 0:
                raise ValueError(f"{input_path.name} has an invalid PDCSAP median")

            flux_unit = table_hdu.columns["PDCSAP_FLUX"].unit or "unknown"
            time_unit = table_hdu.columns["TIME"].unit or "unknown"
            quarter = header.get("QUARTER", primary_header.get("QUARTER"))
            retained_indices = np.flatnonzero(keep)

            for index in retained_indices:
                normalized = float(flux[index] / median_flux)
                error_value = _number_or_none(flux_error[index])
                normalized_error = (
                    None
                    if error_value is None
                    else float(error_value / abs(median_flux))
                )
                rows.append(
                    {
                        "time": repr(float(time[index])),
                        "pdcsap_flux": repr(float(flux[index])),
                        "normalized_flux": repr(normalized),
                        "pdcsap_flux_err": _format_optional(error_value),
                        "normalized_flux_err": _format_optional(normalized_error),
                        "quality": str(int(quality[index])),
                        "cadenceno": str(int(cadence[index])),
                        "quarter": "" if quarter is None else str(quarter),
                        "source_file": input_path.name,
                    }
                )

            input_summaries.append(
                {
                    "filename": input_path.name,
                    "sha256": sha256_file(input_path),
                    "quarter": None if quarter is None else int(quarter),
                    "rows_total": int(len(data)),
                    "rows_nonfinite_time_or_flux": int((~finite_flux).sum()),
                    "rows_nonzero_quality_with_finite_flux": int(
                        (finite_flux & ~quality_ok).sum()
                    ),
                    "rows_retained": int(keep.sum()),
                    "baseline_median_pdcsap_flux": median_flux,
                    "time_unit": time_unit,
                    "time_reference": header.get(
                        "BJDREFI", primary_header.get("BJDREFI")
                    ),
                    "flux_unit": flux_unit,
                }
            )

    if len(target_ids) > 1:
        raise ValueError(
            f"Input files contain multiple KIC targets: {sorted(target_ids)}"
        )

    rows.sort(key=lambda row: float(row["time"]))
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "target_id": None if not target_ids else f"KIC-{next(iter(target_ids))}",
        "preparation_version": 1,
        "method": "finite TIME and PDCSAP_FLUX; SAP_QUALITY == 0; per-product median normalization",
        "output_rows": len(rows),
        "inputs": input_summaries,
    }

    temporary_csv = output_csv.with_name(output_csv.name + ".tmp")
    temporary_metadata = metadata_path.with_name(metadata_path.name + ".tmp")
    try:
        with temporary_csv.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=OUTPUT_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        temporary_metadata.write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
        temporary_csv.replace(output_csv)
        temporary_metadata.replace(metadata_path)
    except OSError:
        temporary_csv.unlink(missing_ok=True)
        temporary_metadata.unlink(missing_ok=True)
        raise

    return output_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input_files",
        nargs="+",
        type=Path,
        help="One or more downloaded Kepler long-cadence FITS files for the same KIC",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination CSV path; a .metadata.json sidecar is created beside it",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace existing output and metadata files",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        output_path = prepare_files(args.input_files, args.output, force=args.force)
    except (OSError, ValueError) as error:
        print(f"Preparation failed: {error}", file=sys.stderr)
        return 1

    print(f"Saved prepared light curve: {output_path}")
    print(f"Saved metadata: {output_path.with_suffix('.metadata.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
