# Architecture and decisions

## Purpose

ReadDesk is an intermediate Python backend/data-pipeline project: fetch heterogeneous feeds, normalize content, deduplicate repeated entries, persist a useful reading library, and recover cleanly from source failures. Its core is a repeatable ingestion pipeline with visible outcomes, rather than an external-service wrapper.

The original published idea is Real Python's intermediate content aggregator: https://realpython.com/intermediate-python-project-ideas/#content-aggregator. This implementation deliberately starts with RSS/Atom instead of scraping arbitrary page layouts. It uses Flask and established libraries; the design below is specific to this project.

## Components and flow

```mermaid
flowchart TD
  WEB["Browser / Flask API"] --> CLAIM["Claim per-source lease"]
  WORKER["Optional APScheduler worker"] --> CLAIM
  CLAIM --> FETCH["Download / parse outside transaction"]
  FETCH --> STORE["Validate lease, upsert articles, record outcome"]
  STORE --> DB["SQLAlchemy / PostgreSQL"]
  DB --> WEB
```

One codebase produces a web process and an optional dedicated worker. The worker is a separate local process/container because embedding a scheduler in a Flask web process can duplicate jobs during reloads or when adding server workers. No scheduler starts on import or in create_app(). The worker process uses APScheduler's blocking scheduler; the database stores due times, failures and lease ownership.

The default Compose deployment has PostgreSQL and the web process. The worker profile is explicitly enabled by the user. Native mode supports SQLite. No message broker is required for this bounded starter.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| App factory | Configure Flask, DB engine, errors, host/origin rules and response headers |
| Routes | Validate JSON/parameters, expose reading/subscription operations, build DTOs |
| Transport | Validate/pin destinations, handle conditional HTTP and bounded responses |
| Parsing | Recognize feeds, normalize links/text/timestamps, enforce entry limits |
| Ingestion | Claim/release leases, apply article updates transactionally, record outcomes/backoff |
| Database/models | Session factory, relational models and migration integration |
| CLI | Explicit initialization, foreground serving and explicit worker/refresh commands |

SQLAlchemy sessions are short-lived context managers. The application does not retain a request session across a network call. Alembic owns schema evolution; initialization never calls create_all().

## Schema

```mermaid
erDiagram
  FEEDS ||--o{ ARTICLES : contains
  FEEDS ||--o{ FETCH_RUNS : records
```

| Table | Important fields | Behavior |
| --- | --- | --- |
| feeds | Name, unique normalized URL, category, enabled/demo flags, HTTP validators, due/check timestamps, failure count, lease token/deadline | Subscription and durable scheduling state |
| articles | Feed ID, URL hash/original link, title/plain summary/author, published/created timestamps, read/saved flags | Unique per source + canonical URL hash |
| fetch_runs | Feed ID, outcome, successful HTTP status, added/updated/skipped counts, detail, completion timestamp | Refresh history |

Dates are stored as UTC-aware values on PostgreSQL. SQLite can return naive dates; the API explicitly treats those stored UTC values as UTC. Display formatting uses the browser's local timezone. Missing/invalid publication dates use the article's first ingestion timestamp and keep that fallback on later refreshes.

Source category is implemented as a label. Article tags, many-to-many folders and separate readers are future model changes. There is no source deletion endpoint; pausing retains history and invalidates in-flight ownership.

## Refresh lifecycle

1. A manual request or worker selects a source.
2. A short conditional UPDATE claims it if enabled, unleased/expired, and (for worker sweeps) due. The lease has a UUID token and a three-minute deadline.
3. The claim commits before network activity.
4. Fetch raw feed bytes with conditional validators. Demo sources read a packaged XML fixture instead.
5. Parse and normalize outside a write transaction.
6. Begin a new transaction, lock the matching feed/token row, and discard stale results if ownership changed.
7. Load matching article identities, insert/update content fields, preserve reading flags, and append a refresh run.
8. Reset failures, advance due time, update validators only after successful parsing, and release the lease atomically with the article changes.

On expected fetch/parse failure, preserve all existing articles and prior validators, store the error, advance due time with exponential backoff, record a failed run and release the lease. Unexpected errors during the final transaction roll it back; the lease eventually expires for recovery. A crash after claiming does not permanently block a source.

The worker considers at most 20 due sources per 30-second sweep and processes them sequentially. Individual success schedules the next refresh 15 minutes later by default. Failure delays are interval × 2^failure_count, capped at one day. Manual refresh bypasses due time but still respects enabled state and active leases. This is a single-worker starter; parallel-worker race evidence is a future milestone.

## Normalization and identity

- Recognize RSS/Atom with feedparser, not a custom XML parser.
- Accept at most 2 MiB of uncompressed feed bytes and process at most 200 entries per refresh.
- Reject DTD/entity declarations before parsing. Degrade usable partially malformed feeds according to feedparser's result; reject unrecognized/no-usable-feed responses.
- Resolve relative article links against the fetched feed URL; reject unsupported schemes, credentials and excessive URL length.
- Canonicalize scheme/host/default port, remove fragments and common tracking parameters, and sort remaining query pairs for identity. Preserve case-sensitive paths and meaningful query values.
- Hash canonical URLs with SHA-256 and enforce uniqueness on `(feed_id, url_hash)`.
- Deduplication is per source, not global across publishers. Different-source copies remain separate. URL-less entries are skipped in the starter.
- The stored link used to open an article remains the normalized original URL, preserving its meaningful query syntax; canonicalization is an identity policy.
- Extract text with Beautiful Soup, remove active/style elements, normalize whitespace and truncate field sizes. The browser uses textContent, not raw HTML insertion.
- Repeated source entries may update title/summary/author/date. They do not reset read/saved flags. The current updated counter counts existing entries processed, even if their fields were unchanged.

## HTTP and address handling

Only public HTTP(S) feeds on ports 80/443 are accepted. Literal private/loopback addresses and local names are rejected before fetch. Every hop resolves DNS, rejects any nonpublic answer, and connects to the selected validated IP. HTTPS retains the original hostname for TLS verification/SNI and the Host header. This avoids validating one DNS answer and connecting to a second one after rebinding.

Automatic redirects/retries are disabled in urllib3; each redirect is revalidated. The fetcher allows at most four attempted hops, does not downgrade HTTPS to HTTP, and drops cache validators across origin changes. It uses operating-system CA trust via Python SSL and does not disable certificate verification or inherit proxy URLs automatically.

Requests ask for identity encoding; compressed responses are rejected in this starter. This simplifies byte limits and avoids unbounded decompression. Some unusual feeds will fail because of this restriction. Connect/read timeouts are five seconds; a monotonic 45-second budget is checked while reading. OS DNS resolution and per-read waits mean this is not a hard process-level wall-clock deadline. Stricter cancellation/isolation belongs to future ingestion hardening.

Local feed development servers are intentionally not fetched through the public-source path. Use the bundled demo or injected mock fetchers for tests. Do not add a blanket allow-private-address flag as a shortcut.

## Browser/API boundary

Flask serves same-origin templates/static assets and JSON. JSON is required for mutations; explicit cross-origin writes are rejected; no CORS permission is installed. Trusted hostnames and loopback-published ports reduce exposure for the local single-user starter. These controls do not replace login/authorization for a shared deployment.

Article summaries are plain text; remote images/iframes are not loaded. Original links open with noopener/noreferrer. Browser requests only hit the local API until the user chooses an external original link. No ads, analytics, external fonts or CDN scripts are included.

## Tradeoffs and next changes

| Choice | Reason | Future trigger |
| --- | --- | --- |
| RSS/Atom first | Stable ingestion format and fewer site-specific rules | Add optional extraction only for a clear permitted use case |
| Separate optional worker | Explicit execution, no duplicate import/reloader jobs | Keep this separation when scaling web serving |
| PostgreSQL + native SQLite | Real runtime DB and accessible local workflow | Keep PostgreSQL as the basis for concurrency claims |
| Plain-text summaries | Simple display model and no active publisher HTML | Rich reading requires a dedicated sanitization design |
| Per-source canonical URL identity | Reproducible and explainable duplicates policy | Add global clustering only if preserving provenance is designed |
| SQL database leases | Durable coordination without Redis/Celery infrastructure | Add queued jobs only after measuring a throughput need |
| SQL LIKE search | Small, dependency-free starting point | PostgreSQL full-text indexing for larger libraries |

Current source lists are unpaginated, refreshes are synchronous in manual API calls, and fetch history has no retention job. These are explicit roadmap items rather than claims of unbounded scalability.
