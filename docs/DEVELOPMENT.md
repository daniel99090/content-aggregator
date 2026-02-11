# Local development and operations

## Execution boundary

The user operates Docker Desktop and chooses when to run services/builds. Do not start/stop Docker Desktop, run Docker commands, install dependencies, or launch web/worker processes during routine editing without an explicit request. Earlier Docker startup attempts in this workspace froze the user's computer. All service commands below are for the user to run when ready.

## Docker workflow

Open Docker Desktop yourself and wait for its Linux engine. From the project directory:

```powershell
.\dev.cmd up
```

This builds/starts the web app and PostgreSQL, applies migrations and seeds the original offline sample. Visit http://localhost:8081. The optional worker is not included in this default startup.

```powershell
.\dev.cmd worker
.\dev.cmd logs
.\dev.cmd status
.\dev.cmd down
```

The worker command explicitly enables scheduled collection. Default helper behavior without a task is status, not startup. The helper never launches Docker Desktop or automatically installs packages.

Direct cross-platform commands:

```shell
docker compose up --build -d app
docker compose --profile worker up --build -d worker
docker compose logs -f app
docker compose --profile worker --profile test ps
docker compose --profile worker --profile test down
```

The named PostgreSQL volume survives normal down. Removing project volumes destroys saved data. To stop collection alone, use `docker compose --profile worker stop worker` yourself; the web reading library remains usable.

The web image runs as an unprivileged user. Images/dependencies are downloaded during the first build. Native Windows Python is not changed. Builds do not silently run tests; use the explicit test task before declaring a build verified.

## Native setup

Source supports Python 3.12+. Docker targets Python 3.15.3. Use a local virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m readdesk serve --initialize
```

Visit http://localhost:8000. Native mode uses SQLite at `instance/readdesk.db` unless database environment settings override it. No Node/npm install is needed. The server runs in the foreground with Waitress; no reloader or scheduler starts automatically.

Apply migrations/seed without starting HTTP:

```powershell
.\.venv\Scripts\python.exe -m readdesk init-db
```

Run the optional worker in another terminal using the same database environment/working directory:

```powershell
.\.venv\Scripts\python.exe -m readdesk worker
```

Or refresh one source once:

```powershell
.\.venv\Scripts\python.exe -m readdesk refresh --feed-id 1
```

Refresh without a feed-id processes currently due sources. Feed IDs are examples; read the source list first. The worker requires an initialized schema. In Compose it waits for app health after app initialization.

## Configuration

| Setting | Default | Scope |
| --- | --- | --- |
| APP_PORT | 8081 | Compose host HTTP port |
| DB_HOST_PORT | 5433 | Compose host PostgreSQL port |
| DB_PASSWORD | reader-local-dev | Local database bootstrap/app credential |
| SEED_DEMO | true | Add sample source/articles only if demo source is absent |
| POLL_INTERVAL_SECONDS | 900, minimum 60 | Due interval after successful refresh |
| INSTANCE_PATH | instance, resolved from working directory | Native SQLite/instance location |
| DATABASE_URL | unset | Explicit SQLAlchemy URL override |
| DB_HOST | unset in native mode | Enables PostgreSQL when set |
| DB_PORT | 5432 | PostgreSQL connection port, not necessarily Compose host port |
| DB_NAME | readdesk | PostgreSQL database |
| DB_USER | reader | PostgreSQL username |

With DB_HOST set, the application builds a SQLAlchemy URL from separate fields, correctly escaping password characters. DATABASE_URL takes precedence if provided. Native SQLite is selected only when neither is provided.

Copy `.env.example` to `.env` for optional Compose overrides. It is ignored by Git and excluded from image context. Native Python does not automatically read that file. For native PostgreSQL, set process environment explicitly, for example DB_HOST=localhost and DB_PORT=5433 when using this project's published database port.

Changing POSTGRES_PASSWORD in Compose does not change the role password inside an already initialized volume. Update PostgreSQL and app settings deliberately if retaining data; do not remove a database volume to hide a configuration mismatch.

SEED_DEMO=false prevents adding the sample. Existing sample rows/read state are retained. Demo refreshes always read the packaged XML and never fetch the placeholder URL. No real source URL is hardcoded or automatically subscribed.

## Test workflows

Native full suite with isolated SQLite files:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Actual-runtime database suite:

```powershell
.\dev.cmd test
```

Equivalent: `docker compose --profile test run --build --rm tests`.

The PostgreSQL test service has its own temporary database, no host port and no persistent runtime volume. TEST_DATABASE_URL must refer to a deliberately isolated database whose name ends in `_test`; fixtures reject other non-SQLite database names before deleting test rows. Tests inject/mock network fetches rather than contacting public feeds.

The suite covers normalization/parsing, HTTP pinning/redirect rejection, API validation, deduplication, reading-state persistence, conditional HTTP, failure handling and lease recovery. It does not yet prove multi-worker concurrency or deployment-scale throughput. Those have dedicated roadmap milestones.

Standard-library-only checks without installing anything:

```powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
python -m unittest discover -s tests -p test_urls_offline.py -v
```

This checks URL rules only. Syntax parsing likewise does not import/execute the Flask stack.

## Dependency updates

Direct versions are pinned. Resolve/install in a fresh virtual environment, inspect the actual transitive license graph, generate a hashed lockfile and record the environment before calling it reproducible. Run pip check and the full suite on intended Python/database versions after updates. Do not choose permissive direct libraries and assume every optional/transitive dependency has been checked.

The project's own source license has not been assigned. Third-party notices must remain with installed/redistributed dependencies. See the dependency inventory for sources.

## Migrations and backups

Alembic revisions are packaged with the app under src/readdesk/migrations. The application init command applies head using the configured engine connection. Add a new revision after a migration has been used; preserve applied revisions. Any future autogeneration helper should still require reviewing generated changes and testing both supported databases.

For a native SQLite backup, stop the web app and worker first and use SQLite's backup API or copy a properly checkpointed database, not an arbitrary live WAL file. A dedicated safe backup/restore helper is planned.

For PostgreSQL, create a custom-format dump with the tools inside its container and copy the file out rather than using binary PowerShell redirection:

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
docker compose exec -T database pg_dump -U reader -d readdesk -Fc -f /tmp/readdesk.backup
$databaseContainer = docker compose ps -q database
docker cp "${databaseContainer}:/tmp/readdesk.backup" artifacts/readdesk.backup
docker compose exec -T database rm /tmp/readdesk.backup
```

Restore rehearsal must target a separate database/container and compare source/article counts, identities and reader state. A successful dump command alone does not establish a verified backup.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Docker unavailable | Open Docker Desktop yourself; the helper will not start it |
| Import/module missing | Install into the intended virtual environment and use its Python executable |
| Database/table missing | Run init-db or serve --initialize with the same settings as the worker |
| Empty native library but Compose has data | Native SQLite and Compose PostgreSQL are separate storage choices |
| Source added but no articles | Select it and refresh manually, or explicitly start the optional worker |
| Paused/already-refreshing conflict | Resume it, or allow current/abandoned lease to finish/expire |
| Host rejected | Use localhost/127.0.0.1; custom/shared host access needs explicit configuration/security work |
| Feed rejected for private address | Local/private feeds are outside the public-source transport policy; use bundled fixtures/mocks for development |
| Compressed feed rejected | Starter requires identity encoding; richer bounded decompression is future work |
| Search unexpectedly finds nothing | Search is literal title/summary LIKE matching, not semantic/full-text search |
| Existing entries counted updated | Updated currently means existing entries processed, not necessarily materially changed |
