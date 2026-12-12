# AstroAgents

AstroAgents investigates **one Kepler light curve at a time**. It
searches for periodic variability and transit-like dips, checks competing
explanations, and saves a report with measurements, source references,
uncertainties and a replayable timeline.

The six LangGraph roles follow deterministic policies. Your question is
recorded with the investigation. Every run uses the same Kepler analysis
plan. No model key, external catalog account or GPU is required.

## Run the demo

Use Docker with Linux containers and the Compose plugin. Run the following
from the repository root with Docker running. The first build needs internet
access for images and packages. The Kepler data is already in the checkout.

```sh
docker compose up --build -d --wait --wait-timeout 180
```

Open [the research workspace](http://127.0.0.1:8080).

1. Enter **KIC-11904148**, select **Use example question**, then **Start investigation**.
2. Follow the timeline. Select a completed tool to inspect its saved result.
3. Open **Plots**, **Report** and **Evidence**. Expect 4,309 retained cadences,
   a Lomb–Scargle periodogram and an abstention on transit characterization.
   This unmodified quarter does not pass the provisional transit screen.
   A phase-folded plot appears only for supported candidates.
4. Save the URL containing `?run=` and reload to reopen the report.

Compose prepares the bundled quarter into a dedicated volume and mounts it
read-only in FastAPI. PostgreSQL stores events and results. Nginx serves the
built React workspace and proxies HTTP and WebSocket traffic. Only the web
port is published, on loopback. This is a trusted local demo without user
authentication.

```sh
docker compose ps -a
docker compose logs api
docker compose down
```

The preparation job should exit with code 0. Normal shutdown retains named
volumes. Run the launch command again to reopen saved runs. Avoid deleting
the database volume if you want to keep them.

### Configuration

Defaults work without an environment file. For overrides copy
[.env.example](.env.example) to `.env` before first launch. Set
`ASTROAGENTS_WEB_PORT` if 8080 is busy. Use a URL-safe local
`POSTGRES_PASSWORD` before database initialization. Changing this variable
later does not rotate the password stored in an existing database.

### Investigate another target

Click **Browse targets** beside the Kepler target field to list public
long-cadence targets from NASA MAST. The first lookup fetches only IDs
and can take a few minutes. You can close the dialog while it loads.
Search with the first digits of a KIC number, page through the results,
or check **Ready locally only**. Select a row to fill the form without
starting a download. **Refresh list** updates the saved index.

Enter a KIC number such as **11904151** (Kepler-10) or **KIC-11904151**.
The workspace reuses prepared data first. For a new target the server
queries NASA MAST for public Kepler long-cadence light curves. It selects
one quarter, preferring the largest reported FITS file, to keep the transit
search within its supported time span. Some KIC entries have no suitable
data. An internet connection is needed for the first retrieval.

Downloads up to **5 MB** start automatically. Larger files and files with
unknown sizes require confirmation. Cancel keeps your form entries and
starts no investigation. Set `ASTROAGENTS_CONFIRM_BYTES` in `.env` and
rerun the launch command to change the threshold. Zero always asks.
The threshold applies to the selected FITS file. Prepared files and
reports take additional disk space.

Watch the download and preparation steps in the timeline. The original
FITS, normalized CSV and metadata persist in the Compose downloads volume.
For manual quarter selection see the [native setup](backend/README.md)
and [MAST retrieval guide](data/README.md).

## Reproduce the controlled benchmark

Install Python 3.12 and keep Docker running. These commands use PowerShell
from the repository root. On macOS or Linux use `python3` to create the
environment and substitute `.venv/bin/python` for the Windows interpreter.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e "./backend[dev]"
.venv/Scripts/python scripts/build_kepler_benchmark.py --output evaluation/generated/pair
.venv/Scripts/python evaluation/runner.py evaluation/generated/pair evaluation/generated/run
.venv/Scripts/python evaluation/runner.py evaluation/generated/pair evaluation/generated/run --rescore
```

Use fresh directories for a new build and run. Reuse the same directories
when rescoring. The runner gives each network-disabled container one
read-only case and reads hidden labels after both containers exit. No
running web stack or database is needed for evaluation.

Inspect `evaluation/generated/run/summary.json` and each case's
`trace.jsonl` and `result.json`. Expect a negative control and a detected
software injection near 3.4102 days. The critic requests one odd/even depth
comparison for the injection. In the reference run all four parameter
errors met their tolerances. Both cases share one development target.
These results cannot establish accuracy across the Kepler population.

## What the workflow checks

The Research Manager selects the fixed plan. The Data Scientist measures
periodicity, box-shaped dips, outliers and signal features. The Signal
Analyst applies the transit screen. The Literature Agent verifies curated
methodological passages. The Hypothesis Agent proposes alternatives and the
Critic can request one further diagnostic. Guardrails check tool scope,
numerical values, claim links and provenance before publication.

A candidate is provisional. The system does not confirm planets. Model
judging, hosted tracing, open-ended research planning, multi-target searches
and independent holdout evaluation are outside this release.

## Guides

- [Release checks and troubleshooting](docs/release.md)
- [API, WebSocket replay and report contracts](docs/api/investigations.md)
- [Frontend development](frontend/README.md)
- [Controlled evaluation and measured results](docs/evaluation/controlled.md)
- [Dataset provenance and scoring rules](docs/16_MVP_Benchmark_Contract.md)
- [Implementation plan](docs/15_MVP_Implementation_Plan.md) and [contributor instructions](AGENTS.md)

The bundled light curve comes from the NASA Kepler mission via the
Mikulski Archive for Space Telescopes. See the [benchmark contract](docs/16_MVP_Benchmark_Contract.md)
for data credits and access terms. The software uses the [MIT License](LICENSE).
