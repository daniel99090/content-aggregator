from datetime import timedelta
from importlib.resources import files

import pytest
from sqlalchemy import func, select, update

from readdesk.demo import seed_demo
from readdesk.errors import Conflict, FetchError
from readdesk.ingestion import claim_feed, refresh_feed
from readdesk.models import Article, Feed, FetchRun, utcnow
from readdesk.parsing import parse_feed
from readdesk.transport import FetchedFeed


def sample(*_args):
    return FetchedFeed(files("readdesk").joinpath("demo/sample.xml").read_bytes(), etag='"v1"')


def test_refresh_deduplicates_and_preserves_reading_state(sessions, source, client):
    result = refresh_feed(sessions, source, force=True, fetcher=sample)
    assert result["added"] == 4
    article = client.get("/api/articles").json["items"][0]
    assert client.patch(f'/api/articles/{article["id"]}', json={"is_read": True, "is_saved": True}).status_code == 200
    repeated = refresh_feed(sessions, source, force=True, fetcher=sample)
    assert repeated["added"] == 0 and repeated["updated"] == 4
    saved = client.get("/api/articles?view=saved").json["items"]
    assert len(saved) == 1 and saved[0]["is_read"] is True
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Article)) == 4


def test_304_reuses_validators_and_preserves_articles(sessions, source):
    refresh_feed(sessions, source, force=True, fetcher=sample)

    def not_modified(_url, etag, _modified):
        assert etag == '"v1"'
        return FetchedFeed(b"", status=304)

    assert refresh_feed(sessions, source, force=True, fetcher=not_modified)["status"] == "not_modified"
    with sessions() as session:
        assert session.get(Feed, source).etag == '"v1"'
        assert session.scalar(select(func.count()).select_from(Article)) == 4


def test_failure_preserves_articles_and_records_backoff(sessions, source):
    refresh_feed(sessions, source, force=True, fetcher=sample)

    def broken(*_args):
        raise FetchError("Upstream is unavailable.")

    assert refresh_feed(sessions, source, force=True, fetcher=broken)["status"] == "failed"
    with sessions() as session:
        feed = session.get(Feed, source)
        assert feed.failure_count == 1
        assert feed.etag == '"v1"'
        assert feed.lease_token is None
        assert session.scalar(select(func.count()).select_from(Article)) == 4
        assert session.scalar(select(FetchRun).order_by(FetchRun.id.desc())).status == "failed"


def test_live_lease_prevents_second_refresh(sessions, source):
    claim_feed(sessions, source, force=True)
    with pytest.raises(Conflict):
        claim_feed(sessions, source, force=True)


def test_expired_lease_can_be_reclaimed(sessions, source):
    first = claim_feed(sessions, source, force=True)
    with sessions.begin() as session:
        session.execute(update(Feed).where(Feed.id == source).values(lease_until=utcnow() - timedelta(seconds=1)))
    second = claim_feed(sessions, source, force=True)
    assert second.token != first.token


def test_stale_worker_cannot_commit_after_lease_replacement(sessions, source):
    def replace_lease(*args):
        with sessions.begin() as session:
            session.execute(update(Feed).where(Feed.id == source).values(lease_token="replacement"))
        return sample()

    with pytest.raises(Conflict):
        refresh_feed(sessions, source, force=True, fetcher=replace_lease)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Article)) == 0


def test_pausing_source_invalidates_inflight_results(sessions, source, client):
    def pause(*args):
        assert client.patch(f"/api/feeds/{source}", json={"enabled": False}).status_code == 200
        return sample()

    with pytest.raises(Conflict):
        refresh_feed(sessions, source, force=True, fetcher=pause)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Article)) == 0


def test_demo_seed_is_repeat_safe_and_never_fetches_network(sessions):
    seed_demo(sessions)
    seed_demo(sessions)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Feed)) == 1
        assert session.scalar(select(func.count()).select_from(Article)) == 4


def test_parser_strips_active_content_and_rejects_unsafe_links():
    xml = b'''<rss version="2.0"><channel><title>Test</title><link>https://example.com</link><description>Test</description>
    <item><title>Safe title</title><link>https://example.com/one</link><description><![CDATA[<script>alert(1)</script><p>Visible text</p>]]></description></item>
    <item><title>Unsafe link</title><link>javascript:alert(1)</link></item></channel></rss>'''
    articles, skipped = parse_feed(xml, "https://example.com/feed")
    assert len(articles) == 1 and skipped == 1
    assert articles[0].summary == "Visible text"


def test_atom_relative_links_and_duplicate_tracking_urls():
    xml = b'''<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom</title><id>test</id><updated>2026-12-16T00:00:00Z</updated>
    <entry><id>one</id><title>One</title><link href="/story?utm_source=a"/><updated>2026-12-16T00:00:00Z</updated></entry>
    <entry><id>two</id><title>One updated</title><link href="https://example.com/story"/><updated>2026-12-16T00:00:00Z</updated></entry></feed>'''
    articles, skipped = parse_feed(xml, "https://example.com/feed")
    assert len(articles) == 1 and skipped == 1
    assert articles[0].title == "One updated"


@pytest.mark.parametrize("payload", [b"not XML", b"<!DOCTYPE rss><rss/>", b"x" * (2 * 1024 * 1024 + 1)])
def test_unusable_feed_rejected(payload):
    with pytest.raises(FetchError):
        parse_feed(payload, "https://example.com/feed")
