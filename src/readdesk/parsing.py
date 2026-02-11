import calendar
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urljoin

import feedparser
from bs4 import BeautifulSoup

from .errors import AppError, FetchError
from .transport import MAX_BYTES
from .urls import canonical_article_url, normalize_url


@dataclass(frozen=True)
class ParsedArticle:
    url_hash: str
    url: str
    title: str
    summary: str
    author: str
    published_at: datetime | None


def plain_text(value, limit: int) -> str:
    soup = BeautifulSoup(str(value or ""), "html.parser")
    for element in soup(["script", "style", "iframe", "object", "svg", "noscript"]):
        element.decompose()
    return " ".join(soup.get_text(" ", strip=True).split())[:limit]


def parse_feed(payload: bytes, base_url: str) -> tuple[list[ParsedArticle], int]:
    if not payload or len(payload) > MAX_BYTES:
        raise FetchError("Feed must contain XML within the 2 MiB limit.")
    declaration_scan = payload.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in declaration_scan or b"<!ENTITY" in declaration_scan:
        raise FetchError("Feeds containing DTD or entity declarations are not accepted.")
    parsed = feedparser.parse(payload, resolve_relative_uris=False)
    if not parsed.get("version") or (parsed.get("bozo") and not parsed.get("entries")):
        raise FetchError("Response is not a usable RSS or Atom feed.")
    articles = {}
    skipped = max(0, len(parsed.entries) - 200)
    for entry in parsed.entries[:200]:
        try:
            link = normalize_url(urljoin(base_url, entry.get("link", ""))) if entry.get("link") else None
            if not link:
                skipped += 1
                continue
            key = hashlib.sha256(canonical_article_url(link).encode()).hexdigest()
        except (AppError, ValueError):
            skipped += 1
            continue
        published = None
        date = entry.get("published_parsed") or entry.get("updated_parsed")
        if date:
            try:
                published = datetime.fromtimestamp(calendar.timegm(date), timezone.utc)
            except (ValueError, OverflowError, OSError):
                pass
        if key in articles:
            skipped += 1
        articles[key] = ParsedArticle(key, link, plain_text(entry.get("title"), 500) or "Untitled article",
                                      plain_text(entry.get("summary", ""), 2000),
                                      plain_text(entry.get("author", ""), 200), published)
    return list(articles.values()), skipped
