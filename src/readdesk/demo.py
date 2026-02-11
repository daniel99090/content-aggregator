from sqlalchemy import select

from .ingestion import refresh_feed
from .models import Feed


def seed_demo(sessions):
    with sessions.begin() as session:
        existing = session.scalar(select(Feed).where(Feed.is_demo.is_(True)))
        if existing:
            return
        feed = Feed(name="ReadDesk sample feed", url="https://example.com/readdesk-demo.xml",
                    category="Demo", is_demo=True)
        session.add(feed)
        session.flush()
        feed_id = feed.id
    refresh_feed(sessions, feed_id, force=True)
