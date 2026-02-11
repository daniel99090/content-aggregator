# ReadDesk — Content Aggregator

A self-hosted RSS/Atom reading workspace built with Flask. Collect articles from selected sources, search your library, save articles for later, and inspect refresh history. This is the second project in the resume-projects workspace.

This is a functional starter implementation with a detailed roadmap. Full dependency installation, application execution, and database integration testing have not been performed in the creation task; see `docs/VERIFICATION.md`.

## What is included

- Add named RSS/Atom sources and organize them with categories.
- Refresh a selected source manually; optionally run a dedicated scheduled worker.
- Parse feeds with feedparser, extract plain-text summaries with Beautiful Soup, and deduplicate entries per source by normalized article URL.
- Preserve read/bookmark state across refreshes; search titles/summaries and filter all/unread/saved or by source.
- Send conditional HTTP requests with ETag/Last-Modified; retain old content on failed refreshes and apply retry backoff.
- Record refresh outcomes and counts, and prevent overlapping refresh commits with expiring per-source leases.
- Serve a responsive browser dashboard from Flask; no Node/npm/frontend server is required.
- Use a bundled sample feed for an offline demonstration without contacting any publisher.
- Include Alembic migrations, Docker Compose, a native SQLite option and mocked-network tests.

## Stack

| Component | Choice | Purpose |
| --- | --- | --- |
| Python | 3.15.3 in Docker; source supports 3.12+ | Current container runtime, with a native development option |
| Web | Flask 3.1.3 | Application factory, API and templates |
| ORM | SQLAlchemy 2.1.10 | Transactions and relational persistence |
| Schema | Alembic 1.20.1 | Versioned migrations |
| Runtime DB | PostgreSQL 19.0 in Compose | Durable local storage |
| Native/test DB | SQLite | Small local setup and fast test option |
| Feed parsing | feedparser 6.0.14 | RSS and Atom parsing |
| HTTP | urllib3 2.8.1 | TLS-verified feed downloads |
| Text extraction | Beautiful Soup 4.15.0 | Convert feed HTML to plain text |
| Scheduling | APScheduler 3.11.3 | Dedicated optional worker process |
| WSGI server | Waitress 3.0.2 | Foreground serving on Windows/Linux |
| PostgreSQL driver | pg8000 1.31.8 | SQLAlchemy-supported driver under BSD-3-Clause |
| Tests | pytest 9.2.0 | API, parser, ingestion and transport tests |

Direct library licenses and primary source links are in `docs/DEPENDENCIES.md`. Versions are pinned at the direct-dependency level. A fully resolved, hashed transitive lockfile has not been generated.

## Start with Docker (user-run)

Open Docker Desktop yourself and wait for its Linux engine to be ready. From this project directory:

```powershell
.\dev.cmd up
```

Then open http://localhost:8081. The first build downloads images and Python dependencies. This task does not execute that command or operate Docker Desktop.

The default setup starts the app and PostgreSQL. The optional feed worker is not started. A sample feed with four original demo articles is seeded locally; its refresh operation reads a bundled XML file rather than accessing the network. The sample article links use example.com placeholders, not real articles.

To collect a real source, add its public RSS/Atom URL, select it in the source filter, then click **Refresh source**. Existing articles remain stored if the source is temporarily unavailable. Refreshing the library itself only reads the local database.

To enable periodic collection when you want it:

```powershell
.\dev.cmd worker
```

The separate worker checks for due sources every 30 seconds; each healthy source is normally due every 15 minutes. There is no scheduler inside the web process or application factory.

## Native setup (user-run)

With Python 3.12+ installed, use a local virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\dev.cmd native
```

Open http://localhost:8000. Native mode defaults to SQLite at `instance/readdesk.db`, applies migrations, and seeds the offline sample feed. No PostgreSQL server is required for this mode. Run the optional worker in a separate terminal using the same environment/database settings:

```powershell
.\.venv\Scripts\python.exe -m readdesk worker
```

The current Windows Python installation is not changed by Docker mode or these project files.

## Useful commands

| Command | Result |
| --- | --- |
| `.\dev.cmd up` | Build and start app + PostgreSQL |
| `.\dev.cmd worker` | Start optional scheduled collection worker |
| `.\dev.cmd logs` | Follow web logs |
| `.\dev.cmd status` | Show project containers; default helper action |
| `.\dev.cmd down` | Stop/remove project containers and network, retain DB volume |
| `.\dev.cmd test` | Build/run tests against isolated PostgreSQL |
| `.\dev.cmd native` | Foreground native app with initialization |
| `.\dev.cmd native-init` | Apply migrations/demo seed without starting a server |
| `.\dev.cmd native-test` | Run pytest using the existing virtual environment |

The helper never starts Docker Desktop or installs packages. Dependencies must be installed explicitly. See the development guide for direct cross-platform commands.

## Project map

| Location | Responsibility |
| --- | --- |
| `src/readdesk/__init__.py` | Side-effect-free package import and app factory |
| `src/readdesk/routes.py` | API, validation, filtering and reading state |
| `src/readdesk/models.py` | Feed, article and refresh-history entities |
| `src/readdesk/database.py` | Engine/session setup and migration entry point |
| `src/readdesk/transport.py` | Public-address-checked, bounded HTTP fetching |
| `src/readdesk/parsing.py` | RSS/Atom normalization and plain-text extraction |
| `src/readdesk/ingestion.py` | Leases, deduplication, transactions and retry metadata |
| `src/readdesk/cli.py` | Initialization, serving, one-shot refresh and optional worker |
| `src/readdesk/migrations` | Alembic schema history |
| `src/readdesk/demo` | Original offline sample feed |
| `src/readdesk/templates`, `static` | Dashboard, styles and browser behavior |
| `tests` | Standard-library checks and dependency-based pytest suite |
| `docs/PROJECT_PLAN.md` | Entire project roadmap and acceptance criteria |
| `docs/ARCHITECTURE.md` | Data flow, schema and design tradeoffs |
| `docs/API.md` | Endpoint reference and examples |
| `docs/DEVELOPMENT.md` | Configuration, workflows and operations |
| `docs/DEPENDENCIES.md` | License inventory and dependency policy |
| `docs/VERIFICATION.md` | Actual check results and remaining checks |

## Current scope

ReadDesk currently has one local reading library. Authentication, multiple readers, OPML import/export, advanced source management, full-text indexes, local recommendation/ranking features, retention jobs and measured performance evidence are future milestones. Read/bookmark state is shared within the current library.

Initial software downloads require internet. Real source collection requires internet access to the source itself. Reading already stored articles and refreshing the bundled demo do not. No cloud account, paid API, email service, identity provider or AI service is required.

The local starter publishes ports to loopback and has no login yet. Raw feed HTML is never rendered, images are not fetched, and full publisher articles are not scraped. External original-article links open in your browser when you choose them.

PostgreSQL persists in a named volume. Normal `down` preserves it; `down --volumes` destroys persisted data and is not used by the helper. The default host ports 8081/5433 avoid the sibling Java project's 8080/5432.
