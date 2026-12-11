"""Download public Kepler long-cadence light curves for one KIC target."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from astroquery.mast import Observations

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "kepler"
TARGET_PATTERN = re.compile(r"(?:KIC[- ]?)?(\d{1,9})", re.IGNORECASE)


def normalize_kic_id(value: str) -> tuple[str, str]:
    """Return canonical KIC and MAST target names from a numeric KIC ID."""
    match = TARGET_PATTERN.fullmatch(value.strip())
    if match is None:
        raise ValueError("Target must be a KIC ID, for example 11904151 or KIC-11904151")

    numeric_id = int(match.group(1))
    if numeric_id <= 0:
        raise ValueError("KIC ID must be a positive integer")

    return f"KIC-{numeric_id:09d}", f"kplr{numeric_id:09d}"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_public_long_cadence_fits(filename: str, product_type: str, rights: str) -> bool:
    return (
        filename.lower().endswith("_llc.fits")
        and product_type.upper() == "SCIENCE"
        and rights.upper() == "PUBLIC"
    )


def download_target(target_id: str, output_dir: Path = DEFAULT_OUTPUT_DIR) -> Path:
    """Retrieve all public long-cadence FITS products for one KIC target.

    MAST creates a ``mastDownload`` directory under ``output_dir``. A JSON
    manifest is written beside it with product URIs, sizes, and checksums.
    Raw files are never modified by the preparation step.
    """
    canonical_id, mast_target = normalize_kic_id(target_id)
    observations = Observations.query_criteria(
        target_name=mast_target,
        obs_collection="Kepler",
    )
    if len(observations) == 0:
        raise RuntimeError(f"MAST returned no Kepler observations for {mast_target}")

    products = Observations.get_product_list(observations)
    selected = products[
        [
            _is_public_long_cadence_fits(
                str(row["productFilename"]),
                str(row["productType"]),
                str(row["dataRights"]),
            )
            for row in products
        ]
    ]
    if len(selected) == 0:
        raise RuntimeError(f"MAST has no public long-cadence light curves for {mast_target}")
    product_uri_by_filename = {
        str(row["productFilename"]): str(row["dataURI"])
        for row in selected
    }

    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = Observations.download_products(
        selected,
        download_dir=str(output_dir),
        cache=True,
        mrp_only=False,
    )

    downloaded: list[dict[str, Any]] = []
    for row in manifest:
        local_value = str(row["Local Path"])
        if not local_value or local_value.lower() == "none":
            continue
        local_path = Path(local_value).resolve()
        if not local_path.is_file():
            continue
        downloaded.append(
            {
                "filename": local_path.name,
                "local_path": str(local_path.relative_to(output_dir)),
                "product_uri": product_uri_by_filename.get(local_path.name),
                "size_bytes": local_path.stat().st_size,
                "sha256": sha256_file(local_path),
                "status": str(row["Status"]),
            }
        )

    if not downloaded:
        raise RuntimeError(f"MAST did not successfully download a light curve for {mast_target}")

    manifest_path = output_dir / f"{canonical_id.lower()}_manifest.json"
    manifest_data = {
        "target_id": canonical_id,
        "mast_target_name": mast_target,
        "mission": "Kepler",
        "product_kind": "public long-cadence light curve",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "MAST Astroquery Observations",
        "products": downloaded,
    }
    manifest_path.write_text(json.dumps(manifest_data, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_id", help="KIC ID, such as 11904151 or KIC-11904151")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"MAST download root (default: {DEFAULT_OUTPUT_DIR})",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        manifest_path = download_target(args.target_id, args.output_dir)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"Download failed: {error}", file=sys.stderr)
        return 1

    print(f"Saved manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
