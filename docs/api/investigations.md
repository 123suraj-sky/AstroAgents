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

Prepare a target using its DR25 long-cadence FITS file. The normal preparation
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
| `POST /api/investigations` | Accepts one `target_id` in canonical KIC form and a nonempty `research_question`. Returns 202, an initial status, and a `Location` header. |
| `GET /api/investigations/{id}` | Returns the original request, state, stage, timestamps, last event sequence, and any failure. States are `queued`, `running`, `completed`, and `failed`. |
| `GET /api/investigations/{id}/result` | Returns the structured `report` and typed `tools` once complete. Pending and failed runs return 409 with a typed failure. |
| `WS /api/investigations/{id}/events?after=0` | Sends JSON events ordered by sequence. Reconnect with the last processed sequence to resume. A terminal event closes the stream normally. Unknown IDs close with 4404 and invalid future cursors close with 4400. |

HTTP failures include `code`, `stage`, `message`, `retryable`, and an
investigation ID where available. Invalid requests return 422. Unknown run IDs
return 404. If an accepted run's target files are missing, read the terminal
failure from status, result, or the WebSocket. Interactive API documentation is at
`/docs`.

Report method references resolve to paths inside the result document. The
report preserves raw product digests, the analyzed CSV digest, coverage,
quality policy, units, and method warnings. Evidence, hypotheses, and critique
sections are empty until the agent workflow supplies those records.

One worker per database runs the queue. After an interrupted process releases
its PostgreSQL session lock, a worker requeues any interrupted investigation
and reruns it from its prepared inputs. Completed reports and events remain
available across restarts. Keep prepared files available and stable while runs
are queued or active.

## Test

From `backend/`, set `ASTROAGENTS_TEST_DATABASE_URL` to a disposable
PostgreSQL database whose role can create schemas, then run `python -m pytest`.
The PostgreSQL integration tests isolate each test in its own schema. They
exercise HTTP submission, live WebSocket events, replay, completed result
retrieval after restart, worker recovery, and typed errors.
