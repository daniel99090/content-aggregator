# API reference

Docker base URL: `http://localhost:8081`. Native base URL: `http://localhost:8000`.

All modifying requests require `Content-Type: application/json`. The current library is single-user and local; authentication and per-reader state are planned. Explicit cross-origin writes are rejected. Unknown JSON fields are rejected.

## Endpoints

| Method | Path | Purpose / success |
| --- | --- | --- |
| GET | `/` | Reading dashboard, 200 |
| GET | `/api/health` | Database connectivity, 200 |
| GET | `/api/summary` | Source/article/unread/saved counts, 200 |
| GET | `/api/feeds` | Source list, 200 |
| GET | `/api/feeds/{id}` | Source state and schedule metadata, 200 |
| POST | `/api/feeds` | Add a subscription, 201 + Location |
| PATCH | `/api/feeds/{id}` | Edit name/category or enabled state, 200 |
| POST | `/api/feeds/{id}/refresh` | Refresh one source synchronously, 200 or recorded failure 502 |
| GET | `/api/feeds/{id}/runs?page=1&size=20` | Paginated refresh history, 200 |
| GET | `/api/articles` | Search/filter/paginate articles, 200 |
| PATCH | `/api/articles/{id}` | Set read/saved flags, 200 |

Pages start at **1**, size defaults to 20 and is limited to 100. Article/history responses use `items`, `page`, `has_more`; one extra row determines whether another page exists. Source lists are not paginated in the starter.

## Subscribe

```json
{
  "name": "A publication",
  "url": "https://example.com/feed.xml",
  "category": "Technology"
}
```

Name: nonblank, max 120 characters. Category: optional, nonblank when supplied, max 40; defaults to General. URL: HTTP(S), max 2048 normalized characters, public host, port 80/443, no embedded credentials. Adding a source saves it without fetching it immediately. DNS addresses are validated when downloading; syntactically valid hosts may still fail to resolve or be blocked then.

URLs are normalized for source uniqueness (host/scheme/default port/fragment); article identity has additional tracking-parameter normalization. The is_demo flag cannot be set by clients.

Example editing/pausing:

```json
{ "name": "Renamed source", "category": "Engineering", "enabled": false }
```

Source URLs cannot be edited yet. Pausing retains articles/history and invalidates in-flight lease ownership. Resuming makes later/manual collection possible; it does not trigger a network request itself.

## Refresh

POST an empty object `{}`. Manual refresh bypasses next-due timing but does not bypass a pause or active lease. It can take time because the request performs a download/parse before responding; queued refresh requests are planned.

```json
{ "status": "success", "added": 4, "updated": 0, "skipped": 0 }
```

A repeated feed may return updated=4 even if all existing content is identical; the current count means existing entries processed. A 304 returns status=not_modified. A failure returns 502 with status=failed, detail and zero counts; existing articles and validators remain intact and the run is recorded.

For the bundled demo, refresh reads the packaged XML rather than making an HTTP request.

## Article query

Supported parameters:

| Parameter | Values |
| --- | --- |
| view | all (default), unread, saved |
| feed_id | Optional integer source ID |
| q | Up to 100 characters, literal case-insensitive title/summary search |
| page | Positive integer, default 1 |
| size | 1–100, default 20 |

Results are ordered by publication time descending, then article ID descending. Paused-source articles remain visible. Search is a SQL LIKE query with literal wildcard escaping, not full-text ranking.

Each item includes id, feed_id, feed_name, url, title, summary, author, published_at, is_read and is_saved. Summaries are plain text. Read/bookmark state is shared in the current single library.

```json
{ "is_read": true, "is_saved": true }
```

PATCH either or both flags. JSON booleans are required; strings and numeric substitutes are rejected. The operation sets a state rather than toggling on the server, so repeating the same request is safe.

## History and errors

Refresh history includes status, successful HTTP status when known, added/updated/skipped counts, detail and finished_at. Failure HTTP status is currently explained in detail rather than always structured in the http_status field. Leases rejected before collection do not create fetch runs.

| Status | Meaning |
| --- | --- |
| 400 | Invalid payload, query, URL or field value |
| 403 | Explicit cross-origin write rejected |
| 404 | Source/article not found |
| 409 | Duplicate source, database constraint, paused/leased source or stale owner |
| 413 | JSON request exceeds 16 KiB |
| 415 | Modifying request is not JSON |
| 502 | Source download/parse failed; prior content retained |
| 500 | Unexpected internal/database failure; local logs contain details |

Standard API errors use `{ "code": "...", "detail": "..." }`. Expected refresh failures include the outcome/count fields instead. Do not parse English messages as permanent error identifiers.

## Offline API walkthrough (user-run)

Start the app with demo seeding, then find the demo source and refresh it:

```powershell
$baseUrl = 'http://localhost:8081'
$sources = Invoke-RestMethod "$baseUrl/api/feeds"
$demo = $sources.items | Where-Object is_demo | Select-Object -First 1
Invoke-RestMethod -Method Post -Uri "$baseUrl/api/feeds/$($demo.id)/refresh" `
    -ContentType 'application/json' -Body '{}'
$articles = Invoke-RestMethod "$baseUrl/api/articles?view=all"
$articleId = $articles.items[0].id
Invoke-RestMethod -Method Patch -Uri "$baseUrl/api/articles/$articleId" `
    -ContentType 'application/json' -Body '{"is_read":true,"is_saved":true}'
Invoke-RestMethod "$baseUrl/api/articles?view=saved"
Invoke-RestMethod "$baseUrl/api/feeds/$($demo.id)/runs"
```

The demo remains four articles after repeated refresh. The saved/read flags persist. No publisher is contacted by these operations.
