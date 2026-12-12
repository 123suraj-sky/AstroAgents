# Data Layout and Workflow

AstroAgents downloads one KIC target at a time and preserves source products.
The raw Kepler archive is large; retrieve only the targets needed for a run or
small benchmark. Never unpack the complete DR25 injection collections for the
MVP.

## Directories

- `raw/validation/` — small retrieval/parser fixtures; not benchmark cases.
- `raw/kepler/` — public MAST light-curve FITS files and per-target download
  manifests.
- `processed/` — cleaned CSVs and JSON processing metadata. Raw FITS files stay
  unchanged.
- `../evaluation/benchmarks/` — source fixtures and evaluator definitions.
  Run `python scripts/build_kepler_benchmark.py` to generate the first pair
  under `../evaluation/generated/`. Supply agents with only one case's input
  directory. See the [benchmark contract](../docs/16_MVP_Benchmark_Contract.md).

## Automatic and manual retrieval

The [workspace](../README.md#investigate-another-target) selects a single
quarter and checks its size before download. The standalone downloader
below retrieves **all** public quarters without a confirmation dialog.

From the repository root, with the [backend environment](../backend/README.md)
installed and internet access for MAST:

```powershell
.venv/Scripts/python scripts/download_data.py 11904151
```

This queries MAST for public long-cadence Kepler light curves, downloads the
matching FITS products under `data/raw/kepler/mastDownload/`, and writes a JSON
manifest containing product URIs, sizes, and checksums. The ID can also be
written as `KIC-11904151`.

The downloader retrieves all public long-cadence quarters for that one target.
For Kepler-10, the current MAST query returned 15 products totaling about 5.9
MB. This is a single-target sample; it does not download a mission-wide archive.

## Prepare a target's FITS products

Choose one downloaded long-cadence quarter for the default search. Read
the manifest and write both files to the target directory used by the
native API. Inspect the available products before selecting a quarter.

```powershell
$root = 'data/raw/kepler'
$manifest = Get-Content "$root/kic-11904151_manifest.json" -Raw | ConvertFrom-Json
$manifest.products | Format-Table filename, size_bytes
$quarter = $manifest.products | Where-Object filename -Like '*-2011177032512_llc.fits' | Select-Object -First 1
if (-not $quarter) { throw 'Select an available quarter from the manifest.' }
$source = Join-Path $root $quarter.local_path
if ((Get-FileHash $source -Algorithm SHA256).Hash -ne $quarter.sha256) { throw 'Unexpected file digest.' }
.venv/Scripts/python scripts/prepare_dataset.py $source --output data/processed/KIC-11904151/light_curve.csv
```

The preparation step keeps rows with finite `TIME` and `PDCSAP_FLUX` and
`SAP_QUALITY == 0`. It normalizes flux to the median of each input product,
retains raw flux, quality, time, errors, cadence, quarter, and source filename,
sorts rows by time, and writes a `.metadata.json` sidecar with input checksums,
units, and retained/rejected row counts. It refuses to overwrite outputs unless
`--force` is supplied.

The box-shaped injected cases described in
[`../docs/16_MVP_Benchmark_Contract.md`](../docs/16_MVP_Benchmark_Contract.md)
are a separate evaluation-preparation step and must store injection truth away
from agent-visible files.
