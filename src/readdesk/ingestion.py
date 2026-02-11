import logging
from dataclasses import dataclass
from datetime import timedelta
from importlib.resources import files
from uuid import uuid4

from sqlalchemy import or_, select, update

from .errors import AppError, Conflict, NotFound
from .models import Article, Feed, FetchRun, utcnow
from .parsing import parse_feed
from .transport import FetchedFeed, fetch_feed

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class FeedClaim:
    id: int
    url: str
    token: str
    is_demo: bool
    etag: str | None
    last_modified: str | None


def claim_feed(sessions, feed_id: int, force=False) -> FeedClaim:
    now = utcnow()
    token = str(uuid4())
    with sessions.begin() as session:
        feed = session.get(Feed, feed_id)
        if not feed:
            raise NotFound("Feed not found.")
        criteria = [Feed.id == feed_id, Feed.enabled.is_(True),
                    or_(Feed.lease_until.is_(None), Feed.lease_until < now)]
        if not force:
            criteria.append(Feed.next_fetch_at <= now)
        changed = session.execute(update(Feed).where(*criteria)
                                  .values(lease_token=token, lease_until=now + timedelta(minutes=3)),
                                  execution_options={"synchronize_session": False}).rowcount
        if not changed:
            raise Conflict("Feed is disabled, already refreshing, or not due yet.")
        return FeedClaim(feed.id, feed.url, token, feed.is_demo, feed.etag, feed.last_modified)


def refresh_feed(sessions, feed_id: int, interval_seconds=900, force=False, fetcher=fetch_feed):
    claim = claim_feed(sessions, feed_id, force)
    try:
        fetched = (FetchedFeed(files("readdesk").joinpath("demo/sample.xml").read_bytes(), final_url=claim.url)
                   if claim.is_demo else fetcher(claim.url, claim.etag, claim.last_modified))
        entries, skipped = ([], 0) if fetched.status == 304 else parse_feed(fetched.body, fetched.final_url or claim.url)
    except AppError as exc:
        return _record_failure(sessions, claim, str(exc), interval_seconds)
    except Exception:
        log.exception("Unexpected ingestion failure for feed %s", feed_id)
        return _record_failure(sessions, claim, "Unexpected feed processing failure. Check local logs.", interval_seconds)

    now = utcnow()
    with sessions.begin() as session:
        feed = session.scalar(select(Feed).where(Feed.id == feed_id, Feed.lease_token == claim.token).with_for_update())
        if not feed:
            raise Conflict("Refresh lease was replaced; stale results were discarded.")
        existing = {article.url_hash: article for article in session.scalars(
            select(Article).where(Article.feed_id == feed_id, Article.url_hash.in_([entry.url_hash for entry in entries])))}
        added = updated = 0
        for entry in entries:
            article = existing.get(entry.url_hash)
            if article is None:
                article = Article(feed_id=feed_id, url_hash=entry.url_hash,
                                  published_at=entry.published_at or now, created_at=now)
                session.add(article)
                added += 1
            else:
                updated += 1
            article.url, article.title = entry.url, entry.title
            article.summary, article.author = entry.summary, entry.author
            if entry.published_at:
                article.published_at = entry.published_at
        feed.last_checked_at = feed.last_success_at = now
        feed.next_fetch_at = now + timedelta(seconds=interval_seconds)
        feed.failure_count, feed.last_error = 0, None
        feed.lease_token = feed.lease_until = None
        if fetched.status == 200:
            feed.etag, feed.last_modified = fetched.etag, fetched.last_modified
        status = "not_modified" if fetched.status == 304 else "success"
        run = FetchRun(feed_id=feed_id, status=status, http_status=fetched.status, added=added,
                       updated=updated, skipped=skipped, detail="", finished_at=now)
        session.add(run)
        return {"status": status, "added": added, "updated": updated, "skipped": skipped}


def _record_failure(sessions, claim, detail, interval_seconds):
    now = utcnow()
    with sessions.begin() as session:
        feed = session.scalar(select(Feed).where(Feed.id == claim.id, Feed.lease_token == claim.token).with_for_update())
        if not feed:
            raise Conflict("Refresh lease was replaced; stale failure was discarded.")
        feed.failure_count += 1
        feed.last_error = detail[:500]
        feed.last_checked_at = now
        feed.next_fetch_at = now + timedelta(seconds=min(86400, interval_seconds * 2 ** min(feed.failure_count, 6)))
        feed.lease_token = feed.lease_until = None
        session.add(FetchRun(feed_id=feed.id, status="failed", detail=detail[:500], finished_at=now))
        return {"status": "failed", "detail": detail[:500], "added": 0, "updated": 0, "skipped": 0}


def refresh_due(sessions, interval_seconds=900):
    with sessions() as session:
        candidates = list(session.scalars(select(Feed.id).where(Feed.enabled.is_(True), Feed.next_fetch_at <= utcnow())
                                         .order_by(Feed.next_fetch_at, Feed.id).limit(20)))
    for feed_id in candidates:
        try:
            refresh_feed(sessions, feed_id, interval_seconds)
        except Conflict:
            continue
        except Exception:
            log.exception("Refresh failed for feed %s; lease recovery permits a later retry", feed_id)
