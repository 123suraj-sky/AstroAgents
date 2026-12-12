# FastAPI development

For the container demo see the [quick start](../README.md). For local changes,
run these PowerShell commands from the repository root with Python 3.12 and
Docker. Skip environment creation if already installed.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -e "./backend[dev]"
docker run --name astroagents-dev -d -p 127.0.0.1:5432:5432 -e POSTGRES_PASSWORD=local_dev -e POSTGRES_DB=astroagents -v astroagents-dev:/var/lib/postgresql/data postgres:17
docker exec astroagents-dev pg_isready -U postgres -d astroagents
```

Wait for PostgreSQL to accept connections. For subsequent sessions use
`docker start astroagents-dev`. An existing database with permission to
create tables works too. Set the following variables in the API terminal.
The native server reads process variables directly. Compose's .env file
does not configure this process.

```powershell
$env:ASTROAGENTS_DATABASE_URL = 'postgresql://postgres:local_dev@127.0.0.1:5432/astroagents'
$env:ASTROAGENTS_LIGHT_CURVE_DIR = Join-Path $PWD 'data/processed'
$source = 'evaluation/benchmarks/kepler_dr25/kplr011904148-2011177032512_llc.fits'
.venv/Scripts/python scripts/prepare_dataset.py $source --output data/processed/KIC-11904148/light_curve.csv
.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Skip preparation if the target is already present. Keep each CSV and its
metadata sidecar together. See [dataset retrieval](../data/README.md) for
more targets. Set the optional `ASTROAGENTS_NASA_ADS_TOKEN` only for live
bibliographic leads. Curated evidence works offline.

Open [API docs](http://127.0.0.1:8000/docs) or start the
[workspace](../frontend/README.md) in another terminal. The health route
only checks the HTTP process. Investigations require database configuration.
See [contracts](../docs/api/investigations.md) and [tests](../docs/release.md).
Stop Uvicorn with Ctrl+C and the local database with `docker stop astroagents-dev`.
