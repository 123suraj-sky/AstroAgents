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

## Retrieve one target

From the repository root, with backend dependencies installed:

```powershell
python scripts/download_data.py 11904151
```

This queries MAST for public long-cadence Kepler light curves, downloads the
matching FITS products under `data/raw/kepler/mastDownload/`, and writes a JSON
manifest containing product URIs, sizes, and checksums. The ID can also be
written as `KIC-11904151`.

The downloader retrieves all public long-cadence quarters for that one target.
For Kepler-10, the current MAST query returned 15 products totaling about 5.9
MB. This is a single-target sample; it does not download a mission-wide archive.

## Prepare a target's FITS products

Pass one or more quarter FITS paths for the same KIC and choose the output
path. This example prepares the validation fixture only:

```powershell
python scripts/prepare_dataset.py data/raw/validation/mastDownload/Kepler/kplr011904151_lc_Q111111110111011101/kplr011904151-2009131105131_llc.fits `
  --output data/processed/KIC-11904151.csv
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
