# Release checks for the Kepler MVP

Run from the repository root. Start the [Compose demo](../README.md) and
install the Python development environment as described there. The first
build needs access to Docker Hub, npm and PyPI. No MAST download is needed.

## Check the deployed workspace

With Node.js 24, run the following against the local demo. This creates a
saved baseline investigation in its database. Pass an alternate origin as
the first argument if you changed the web port.

```sh
node scripts/check_release.mjs
```

The check requests the built workspace bundle, submits the bundled KIC,
checks the ordered WebSocket stream, reconnects using a sequence cursor,
and retrieves the status, cadence snapshot and report. It verifies the
expected abstention, hypotheses, critique and citation. Open the printed
URL and reload. Check that the timeline, light curve, periodogram and
verified evidence reappear. The inactive phase plot explains why no fit
was adopted. Match the run UUID to the JSON events in
`docker compose logs api`. A progress event and an internal trace span
have different sequence counters.

## Run automated checks

Use a disposable PostgreSQL instance separate from the demo. Wait for
`pg_isready` to report that the server accepts connections before testing.
These commands use PowerShell. The tests create and drop their own schemas.

```powershell
docker run --rm -d --name astroagents-release-tests -e POSTGRES_PASSWORD=local_test -p 127.0.0.1:55437:5432 postgres:17
docker exec astroagents-release-tests pg_isready -U postgres
$env:ASTROAGENTS_TEST_DATABASE_URL = 'postgresql://postgres:local_test@127.0.0.1:55437/postgres'
Push-Location backend
../.venv/Scripts/python -m ruff check app tests
../.venv/Scripts/python -m mypy app
../.venv/Scripts/python -m pytest -q tests ../evaluation/test_runner.py
Pop-Location
docker stop astroagents-release-tests
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
```

Check for skipped integration tests if the database variable is missing.
The suite covers fixture handling, analysis, invalid and missing targets,
persistence, recovery, bounded critique, tool permissions, evidence and
numerical guardrails, trace integrity and metric edge cases.

Run the [benchmark commands](../README.md#reproduce-the-controlled-benchmark)
including rescoring. Check both case IDs, the trajectory flags, the
baseline abstention and all four injected tolerances. See the
[reference measurements](evaluation/controlled.md) for expected coverage.

## Troubleshooting

- **Port unavailable.** Set ASTROAGENTS_WEB_PORT in .env and recreate
  the web service with the launch command. The Compose database has no
  published port. The native API and tests use separate database URLs.
- **Preparation failed.** Inspect `docker compose logs prepare`. Check that
  the tracked quarter FITS file is present and Docker can read the checkout.
  Preparation refreshes only the bundled target in its own demo volume.
- **Storage unavailable.** Inspect `docker compose logs db api`. For native
  development, check ASTROAGENTS_DATABASE_URL in the Uvicorn terminal.
  A response from /health alone does not verify the worker.
- **Unknown target.** Check the KIC number and availability of public
  long-cadence data at MAST. For manually prepared targets check the
  [data guide](../data/README.md) and the metadata sidecar.
- **Evaluation directory exists.** Keep prior artifacts for comparison
  and choose new paths. Never mount the evaluator directory into the API.
