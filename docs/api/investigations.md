# Investigation API

The investigation API runs the deterministic Kepler analysis on one prepared
target. PostgreSQL stores the submitted request, current status, ordered
events, and final report and tool outputs. All timestamps are UTC. The API
serves a trusted, single-user development environment.

## Run locally

Install the backend and development dependencies. Use an existing PostgreSQL
database or start a local development instance. The database role must be able
to create tables in its schema. Startup initializes the investigation tables.

```powershell
docker run --name astroagents-postgres -d -p 127.0.0.1:5432:5432 -e POSTGRES_PASSWORD=local_dev -e POSTGRES_DB=astroagents -v astroagents-postgres:/var/lib/postgresql/data postgres:17
$env:ASTROAGENTS_DATABASE_URL = 'postgresql://postgres:local_dev@127.0.0.1:5432/astroagents'
```

Optionally prepare a target using its DR25 long-cadence FITS file. The normal preparation
script writes both files required by the API. Store each target at
`<light-curve-dir>/<KIC-ID>/light_curve.csv` with its
`light_curve.metadata.json` sidecar. Prepare a single quarter for the default
science search. The default directory is `data/processed` in the repository.
Set `ASTROAGENTS_LIGHT_CURVE_DIR` to override it.

```powershell
$source = 'evaluation/benchmarks/kepler_dr25/kplr011904148-2011177032512_llc.fits'
python scripts/prepare_dataset.py $source --output data/processed/KIC-11904148/light_curve.csv
cd backend
python -m uvicorn app.main:app --port 8000
```

Start the API in one terminal and submit a request from another.

```powershell
$api = 'http://127.0.0.1:8000'
$body = @{ target_id = 'KIC-11904148'; research_question = 'Does this curve show a repeating transit-like signal?' }
$run = Invoke-RestMethod -Method Post -Uri "$api/api/investigations" -ContentType 'application/json' -Body ($body | ConvertTo-Json)
$location = "$api/api/investigations/$($run.investigation_id)"
Invoke-RestMethod -Uri $location
# Fetch once status is completed.
Invoke-RestMethod -Uri "$location/result"
```

| Endpoint | Contract |
|---|---|
| `POST /api/investigations` | Accepts one `target_id` in canonical KIC form and a nonempty `research_question`. Returns 202 with status and a `Location` header when accepted. See download confirmation below. |
| `GET /api/investigations/{id}` | Returns the original request, state, stage, timestamps, last event sequence, and any failure. States are `queued`, `running`, `completed`, and `failed`. |
| `GET /api/investigations/{id}/result` | Returns the structured `report` and typed `tools` once complete. Pending and failed runs return 409 with a typed failure. |
| `WS /api/investigations/{id}/events?after=0` | Sends JSON events ordered by sequence. Reconnect with the last processed sequence to resume. A terminal event closes the stream normally. Unknown IDs close with 4404 and invalid future cursors close with 4400. |

### Browse targets

`GET /api/targets` reads the public Kepler long-cadence observation
index from [MAST](https://mast.stsci.edu/api/v0/pyex.html). The server
requests only target names, deduplicates KIC numbers, sorts them numerically
and saves the snapshot in the downloads directory. The first request
starts a background fetch. Poll the same URL while `updating` is true.
Use `refresh=true` once to replace the snapshot. An unsuccessful refresh
returns a warning and keeps the last usable list.

Use `prefix=11904` to match leading digits, `local=true` to restrict
results to prepared targets, and `page=2` for the next ten entries.
The response includes `total`, `matched`, `page`, `page_size`, `fetched_at`,
`updating`, `warning`, and `items` containing `target_id` and `prepared`.
Listing never retrieves FITS files. The investigation submission still
checks product availability and the selected file size.

### Download confirmation

The server checks prepared and cached targets before contacting MAST.
For an uncached target, missing public long-cadence products return 404
and archive lookup errors return 503. A product larger than
`ASTROAGENTS_CONFIRM_BYTES` (default 5,000,000), or without a known size,
returns 409 with `code=confirm_download`, `target_id`, `product` (filename,
URI and nullable size_bytes), `threshold_bytes` and `confirmation`. No run
has been queued. After explicit approval repeat the POST with the same
body and `?confirm_download=<confirmation>`. The server checks the
selection again. A changed product requiring approval produces a new prompt.
To cancel, send nothing. Clients cannot supply a download URL.

The accepted status carries the selected product in `download` when
retrieval is needed. The worker rechecks the cache, then emits `download`
and `prepare` stages. Size mismatches and invalid FITS files stop the run
before publication to the cache. Native cache storage defaults to
`downloads/` under the prepared root. Set `ASTROAGENTS_DOWNLOAD_DIR` to
choose another writable path. The isolated benchmark bypasses this API.

Other HTTP failures include `code`, `stage`, `message`, `retryable`, and an
investigation ID where available. Invalid requests return 422. Unknown run IDs
return 404. If an accepted run's target files are missing, read the terminal
failure from status, result, or the WebSocket. Interactive API documentation is at
`/docs`.

Report method references resolve to paths inside the result document. The
report preserves raw product digests, the analyzed CSV digest, coverage,
quality policy, units, and method warnings.

## Research workspace

With the API running, run `npm ci` and `npm run dev` in `frontend/`, then
open the URL printed by Vite. Vite proxies HTTP and WebSocket requests under
`/api` to `http://127.0.0.1:8000`. Set `ASTROAGENTS_API_PROXY` before starting
Vite to change the upstream. Production hosting must forward same-origin
`/api` requests and WebSocket upgrades to FastAPI.

Enter a KIC target and a research question. The run URL can reopen
the investigation and replay its timeline. Completed runs have plot CSVs
and a report. New results persist the analyzed cadence time and normalized
flux under `tools.light_curve`, with the source SHA-256. The periodogram uses
the saved Lomb–Scargle grid. The phase plot uses the validated BLS period
and epoch when the candidate screen passes. Earlier results remain readable
and may have no saved cadence series.

## Agent workflow

The LangGraph run moves through Research Manager, Data Scientist, Signal
Analyst, Literature Agent, Hypothesis Agent, and Critic before producing the
report. The agents use deterministic policies and run without model
credentials. The Data Scientist alone reads raw curve values and runs
scientific tools. The Literature Agent retrieves evidence and checks citations.
The remaining roles work from scoped, structured summaries.

A supported BLS candidate lets the Critic request one odd/even depth check at
the fitted ephemeris. The Data Scientist compares weighted in-transit flux
across alternating events and propagates flux uncertainty. Each group needs
at least two windows with at least two cadences each. The Hypothesis Agent
and Critic reconsider the explanations afterward. A repeated request is
recorded as blocked. A baseline without a supported candidate goes directly
from critique to report. The provisional depth-difference screen supplies
follow-up evidence and cannot establish or rule out a planetary origin.

Agent and tool events carry a `workflow` object with the role, iteration, and
tool name where applicable. A successful tool event links to its result by
JSON pointer within the completed result document. The report records
observations, hypotheses, critique, and the outcome of any additional
analysis.

One worker per database runs the queue. After an interrupted process releases
its PostgreSQL session lock, a worker requeues any interrupted investigation
and reruns it from its prepared inputs. Completed reports and events remain
available across restarts. Keep prepared files available and stable while runs
are queued or active.

## Literature and scientific verification

Both signal paths retrieve from a versioned four-source Kepler methods
catalog. The Literature Agent selects search topics from the measured
signal classification and ranks passages by topic overlap. Curated evidence
contains a reviewed paraphrase, source location, catalog version and a
methodological link to a report hypothesis. The catalog covers aliases,
box-fitting transit searches, odd/even diagnostics, and Kepler vetting.

Set `ASTROAGENTS_NASA_ADS_TOKEN` in the API process to add a live NASA ADS
metadata search. It sends one fixed topic query per investigation, requests
up to five records, and uses a socket timeout and response-size limit. It
sends no target flux, target identifier or research question. Duplicate
records are removed by DOI or bibcode. If ADS is unavailable, the report
retains curated evidence and records the provider error as a limitation.
The local corpus uses topic matching and requires no embedding service.

The report's `citation_checks` marks reviewed catalog matches as `verified`,
ADS citations with bibliographic metadata as `metadata_only`, and rejected
candidates as `rejected`. A verified check covers the catalog identity,
paraphrase, locator and appropriate methodological link. ADS leads appear
in references and do not count as evidence supporting a target claim.
Rejected candidates are excluded from literature evidence.

Every numerical observation links to its value in the deterministic tool
result through `value_reference` and, where present, its error through
`uncertainty_reference`. The report guard checks the value, unit, operation
and uncertainty against the saved artifact. The tool guard checks the
input digest, coverage, numerical ranges, BLS decision and consistency of
derived diagnostics. An inconsistency fails the investigation before the
report is published. Target hypotheses and conclusions link to measured
observations, with separate methodological links in literature evidence.


## Test

From `backend/`, set `ASTROAGENTS_TEST_DATABASE_URL` to a disposable
PostgreSQL database whose role can create schemas, then run `python -m pytest`.
The PostgreSQL integration tests isolate each test in its own schema. They
exercise HTTP submission, live WebSocket events, replay, completed result
retrieval after restart, worker recovery, verified and rejected citations,
and blocking of inconsistent numerical observations.
