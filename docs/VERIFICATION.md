# Verification record

## Docker test follow-up - December 16, 2026

The user explicitly authorized Docker testing and confirmed Docker Desktop was ready. All three project Compose configurations passed `docker compose --profile test config --quiet`.

Docker engine access from the current tool session is blocked: `docker version`, `docker info` and `docker ps` return `permission denied while trying to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`. The CLI reports version 29.5.2, context desktop-linux. An earlier attempt before Desktop was ready returned a missing-engine-pipe error.

No container image build, container test suite or running-app verification was possible in this follow-up. No application code, user data, Docker Desktop settings, permissions or Docker context was changed. Resolve this session's engine-access permissions before retrying the authorized Docker tests. The earlier lightweight results below remain valid, but are not substitutes for container/runtime tests.

Created December 16, 2026. This record separates execution evidence from written/configured tests.

## Executed lightweight checks

| Check | Result | Actual scope |
| --- | --- | --- |
| Standard-library URL-rule tests | PASS — 12 tests | Executed with the installed Python 3.12.5; scheme/host/port/credentials, identity normalization and private literal/name rejection |
| Python AST parse | PASS | Application, migrations and test source parse; imports/dependencies not exercised |
| pyproject.toml parse | PASS | Package metadata parses; nine runtime dependencies pinned |
| Browser JavaScript node --check | PASS | JavaScript syntax only |
| PowerShell helper parser | PASS | dev.ps1 parses without errors; script not executed |
| Final file/fixture checks | PASS | 42 project files; required documents/resources, sample XML syntax, whitespace and CRLF verified; URL tests rerun after final URL changes |

No Docker command, Docker Desktop operation, web server, background worker, dependency installation or real feed download was performed during creation of this project.

## Not yet executed

- Dependency installation/resolution, pip check, fully hashed transitive lockfile and transitive-license audit.
- Full Flask/SQLAlchemy/feedparser/urllib3/Beautiful Soup/APScheduler application imports and runtime behavior.
- Alembic migration execution on SQLite/PostgreSQL and packaged-install resource checks.
- Full pytest suite and PostgreSQL behavior, including lease SQL/driver rowcount semantics.
- Docker image builds, Compose configuration/runtime validation and health checks.
- Browser walkthrough against a running backend, real feed interoperability or memory/load measurements.

The necessary third-party libraries were not installed on the host during inspection. They were not installed for this task. Direct dependency/version/license references were checked using primary online sources, which does not replace an installed-environment test.

## Included test coverage

- URL normalization and rejected schemes/credentials/private literal hosts.
- RSS plain-text extraction, unsafe-link rejection, Atom relative links, tracking-link duplicates and unusable/oversized/entity-declaration payloads.
- Refresh inserts, repeat deduplication and preservation of read/bookmark flags.
- Conditional 304 handling without losing validators/articles.
- Failed refresh retains prior content and records backoff/error history.
- Active lease conflicts, expired lease reclaim, stale owner rejection and pause invalidation.
- Offline demo initialization repeat safety.
- Real Flask test-client API routes, input/pagination/boolean validation, duplicate source handling, source detail, reading views, summary and history.
- Mocked HTTP address pinning with TLS hostname/Host preservation, private/mixed DNS rejection and private redirect rejection.

All dependency-based tests are written but unexecuted. SQLite tests cannot establish PostgreSQL concurrency behavior. Mocked transport tests do not establish real network/TLS interoperability. Performance claims require measured evidence.

## User-run completion checklist

- [ ] Install dependencies in a local virtual environment or build the container when ready.
- [ ] Resolve transitive dependency licenses and generate a reproducible lockfile.
- [ ] Apply migrations to a fresh DB and repeat initialization without duplicates.
- [ ] Run the complete native pytest suite.
- [ ] Run the isolated PostgreSQL pytest suite.
- [ ] Verify packaged templates/static/migrations/demo resources are included.
- [ ] Open the dashboard, use the sample, save/read an article and refresh it without losing state.
- [ ] Add and refresh a chosen public feed; inspect conditional/failure history.
- [ ] Explicitly start/stop the optional worker and verify due-source behavior.
- [ ] Confirm sources, articles and reading flags survive restart.

Record exact results/versions before checking items off. Do not describe the project as fully runtime-verified until these steps pass.
