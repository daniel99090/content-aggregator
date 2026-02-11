# Complete project outline

## Goal

Deliver an intermediate Flask portfolio project that demonstrates repeatable data ingestion, normalization, deduplication, persistence, search and failure recovery. A reviewer should be able to run everything locally and explain what happens when sources change, fail, repeat content or return malformed data.

The product is a personal reading workspace. A reader subscribes to public RSS/Atom sources, browses a combined library, searches articles, marks reading progress and bookmarks items. Required infrastructure must be self-hosted; no paid APIs, hosted database, external identity, email account or AI service is needed. Use established libraries under permissive licenses and track dependency/license choices.

## Starter delivered

- [x] Flask application factory, JSON API and responsive reading dashboard.
- [x] SQLAlchemy entities, Alembic migration and SQLite/native + PostgreSQL/Compose settings.
- [x] Source creation, category labels, pause/resume and manual refresh.
- [x] RSS/Atom parsing with feedparser; plain-text extraction with Beautiful Soup.
- [x] Per-source canonical-link identity and repeat refresh without resetting read/bookmark flags.
- [x] Conditional HTTP validators, response/entry limits and public-address checks per hop.
- [x] Expiring source leases, token-checked commit, refresh history and exponential failure backoff.
- [x] Optional dedicated APScheduler worker; no automatic worker on app import/startup.
- [x] Search, all/unread/saved views, source filtering and article pagination.
- [x] Original offline sample feed and deterministic mocked-network tests.
- [x] User-run Docker/native helpers and development/architecture/API/license documentation.
- [ ] Full installed-environment execution, migration verification and PostgreSQL integration pass recorded. See verification log; written tests are not proof that they pass.

## Finished core user journeys

1. Add a source, validate a working feed, and see imported articles with source attribution.
2. Refresh repeatedly without duplicates; reading/bookmark state survives source content changes.
3. Read/search/filter across sources, organize them, and save a useful collection.
4. Inspect when a source last succeeded and understand refresh failures without losing stored content.
5. Recover after app/worker restart, abandoned leases and transient upstream failures.
6. Import/export subscriptions and move a reading library between local environments.
7. Authenticate locally before sharing the installation with another person.
8. Run a repeatable fixture-based pipeline demonstration with measured outcomes and no required external accounts.

## Milestone 0 — Verify and stabilize the starter

Tasks:

- The user runs the native or Docker setup when ready; the assistant must not operate Docker Desktop or start services without a new explicit request.
- Resolve/install the declared dependencies in an isolated environment; run pip check and the complete test suite.
- Verify packaged migrations/templates/static files/demo XML are present, not merely available in an editable checkout.
- Apply migrations to fresh SQLite and PostgreSQL databases, restart and apply them again, and confirm no duplicate seed content.
- Exercise source creation, manual demo refresh, read/bookmark controls, search/paging and fetch history through the UI/API.
- Run PostgreSQL tests with the dedicated temporary database; record versions and exact results.
- Resolve transitive dependencies, review their licenses and generate a reproducible lockfile with hashes. Keep a resolved dependency/license inventory beside the direct-dependency inventory.

Acceptance: first app startup succeeds, native and PostgreSQL suites pass, packaged installation works, read state survives restart, and verification/license documents reflect actual evidence.

## Milestone 1 — More complete subscription management

Tasks:

- Add editable source URLs with explicit identity/change semantics. Changing a URL must invalidate validators and leases safely.
- Validate feed usability through a preview step without automatically subscribing to arbitrary redirected resources.
- Add category filtering and source pagination/search, with clear active/paused/failing counts.
- Add import/export through OPML using a well-maintained permissive library if warranted; validate file size, entry count, duplicate URLs and nested folder labels.
- Make source removal explicit: archive by default, preserve article/history provenance, and provide a separate confirmed deletion policy only if needed.
- Add a source details view with metadata, next scheduled refresh and full paginated history.

Acceptance tests: duplicate imports are repeat-safe; invalid entries produce useful row-level results; paused sources do not ingest; URL changes cannot reuse inappropriate validators or allow stale workers to publish results.

## Milestone 2 — Durable ingestion coordination and richer failure handling

Tasks:

- Expand mocked transport coverage: redirect loops, missing Location, host changes, downgrade, compression, oversized/chunked bodies, slow reads and malformed validators.
- Record structured failure codes, attempts and duration in FetchRun, including unsuccessful HTTP status and relevant retry metadata.
- Respect Retry-After for throttled/unavailable sources within a bounded scheduling policy.
- Add retry jitter and per-domain pacing so a set of sources on one host is treated respectfully.
- Use a bounded resolver/process-level timeout design where strict elapsed-time cancellation is required; document the current OS DNS limitation.
- Add durable request-to-worker refresh queuing before manual refresh latency becomes a UI problem. Prefer PostgreSQL coordination over adding a broker by default.
- Add multi-worker claiming tests with independent PostgreSQL connections. Consider SKIP LOCKED for efficient batch claiming only after measuring the need.
- Add worker readiness/status and distinguish an idle healthy worker from an abandoned lease or disabled scheduler.

Acceptance: a source has at most one current accepted ingestion owner, replaced owners cannot publish stale results, retries respect timing rules, and process restart recovers abandoned work without duplicate entries.

## Milestone 3 — Stronger content identity and data quality

Tasks:

- Define/test URL canonicalization edge cases: tracking keys, duplicate query parameters, escaped paths, redirects, trailing slash differences and signed links.
- Preserve publisher identifiers and source-provided modification dates alongside URL identity. Add a deliberate fallback identity for linkless entries, rather than silently changing the current skip policy.
- Distinguish unchanged existing entries from materially updated entries in refresh counters.
- Add content fingerprints and optional global duplicate grouping while retaining separate publisher/source provenance.
- Add a meaningful policy for date anomalies, future dates, missing authors, changed titles and unusually long summaries.
- Add complete golden fixtures for RSS 2.0, RDF/RSS 1.0 and Atom, non-UTF-8 encodings, relative links, malformed-but-usable feeds and unsupported payloads.
- Track rejected-entry reasons without retaining raw executable publisher HTML in display fields.

Acceptance: repeat ingestion is deterministic, identities are stable across supported source changes, read/save state is preserved, and fixture-based data-quality counts are reproducible.

## Milestone 4 — Local identity and per-reader state

Tasks:

- Introduce database-backed local users and a well-maintained permissive authentication/session approach. Passwords are hashed using a standard password-hashing implementation.
- Add login/logout, HttpOnly cookies, CSRF protection for authenticated browser writes, session expiration and permission tests.
- Move is_read/is_saved from the shared article row into reader-article state. Keep normalized content separate from individual reading preferences.
- Decide whether subscriptions are shared or reader-owned; enforce that choice at the API/database level.
- Implement an explicit first-user setup flow and development-only seed accounts without committing real secrets.
- Protect administrative source settings, imports and refresh actions appropriately.

Acceptance: one reader's flags cannot affect another's, API authorization is enforced independently of UI controls, and the entire identity flow works without a hosted provider.

## Milestone 5 — Reading workflow and search

Tasks:

- Add bulk mark-read/unread actions with bounded requests and clear filter scope.
- Add tags/folders for saved articles and lightweight reading notes if they improve the product's focus.
- Add date/category/source/status filter combinations and shareable URL query state.
- Introduce PostgreSQL full-text search with indexed ranking and document the SQLite fallback separately.
- Add cursor pagination for large result sets and define stable ordering when publication dates match or change.
- Add keyboard-friendly navigation, accessible status feedback and focused mobile testing.
- Keep source attribution/original links visible. Full-article extraction is optional and requires its own design and usage policy; do not make scraping every publisher a prerequisite.

Acceptance: common queries use indexes on a representative local dataset, reading controls remain responsive, filter state is predictable and keyboard-only use works.

## Milestone 6 — Operations, retention and portability

Tasks:

- Add controlled retention of refresh history and stale content, while preserving saved articles and user notes.
- Implement a local database export/backup and restore rehearsal into an isolated database. Record counts and identity/state comparisons after restore.
- Add structured logs with feed/run identifiers, durations and result counts. Do not log URL credentials/query secrets or raw feed bodies.
- Add health/status views for web, database and worker, plus local operational instructions.
- Document direct dependency upgrades, lockfile refresh and resolved-license review. Keep required software permissively licensed.
- Add an optional local metrics profile only if it supports measured pipeline work; no hosted monitoring account.

Acceptance: restart/restore preserves subscription and reader state, retention is bounded and explainable, backups are actually restored in a separate environment, and all operational steps remain local.

## Milestone 7 — Portfolio evidence and presentation

Tasks:

- Seed a representative fixture corpus with expected article counts, duplicate rates, malformed cases and reading-state checks.
- Measure ingestion throughput, per-feed latency, query latency, memory and failure recovery on documented hardware/database versions.
- Add a repeatable concurrency/failure demonstration using only local fixtures/mocks; do not benchmark uncontrolled public publishers.
- Record before/after query plans for full-text search or identity lookup improvements.
- Prepare screenshots and a short walkthrough: add source, refresh, inspect failures, repeat refresh, preserve bookmark, search and export.
- Explain design tradeoffs: separate worker, per-source identity, public-address pinning, transaction boundaries and PostgreSQL versus SQLite.
- Write resume bullets with implemented behavior and measured results. Do not invent users, usage volume or production traffic.

Acceptance: a reviewer can reproduce setup, tests, demo and claimed measurements using the repository alone after installing prerequisites.

## Optional extensions after the core

| Extension | Resume-relevant skill | Constraint |
| --- | --- | --- |
| Local topic classification | Data preparation, evaluation and model inference | Use a small local model, permissive packages/model license, no paid inference API |
| Local digest generation | Scheduling and deterministic summarization | In-app digest first; email sending remains optional |
| Recommendation ranking | Explicit/implicit feedback and ranking evaluation | Compare to a simple baseline; do not claim effectiveness without evaluation |
| Global duplicate clustering | Similarity features and provenance modeling | Preserve original source records and user-state mappings |
| Optional queued ingestion | Durable jobs, retries and worker scaling | Add infrastructure only for a demonstrated need |

## Planned schema evolution

- Source validation/status codes, pacing metadata and archive state.
- Imported subscription batches and per-row outcomes.
- Publisher identifiers, material content fingerprints and rejected-entry reasons.
- Local users, source ownership/subscriptions and reader-article state.
- Saved collections/tags/notes and optional search vector indexes.
- Durable refresh job records and retention bookkeeping if introduced.

Each change uses a new reviewed Alembic revision and a migration/restore strategy for existing content. Never use uncontrolled create_all() as a substitute for migrations.

## Definition of done

- Relevant user journey works through API and UI.
- Existing content and reading state survive refresh/restart/failure paths.
- Necessary automated tests pass on the intended database and execution is recorded.
- Migration and packaging behavior are verified from a fresh environment.
- Dependencies are established, license choices are recorded, and no required paid/cloud service is added.
- Documentation separates delivered features from future work and measured evidence from assumptions.
