from datetime import timezone

from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy import func, or_, select, text

from .errors import AppError, NotFound
from .ingestion import refresh_feed
from .models import Article, Feed, FetchRun
from .urls import feed_url

api = Blueprint("api", __name__)
pages = Blueprint("pages", __name__)


def sessions():
    return current_app.extensions["db_sessions"]


def iso(value):
    if value is None:
        return None
    return value.replace(tzinfo=value.tzinfo or timezone.utc).isoformat()


def payload(allowed, required=()):
    data = request.get_json()
    if not isinstance(data, dict) or set(data) - set(allowed) or set(required) - set(data):
        raise AppError("JSON must be an object containing the documented fields only.")
    return data


def string_field(data, field, limit, default=None):
    value = data.get(field, default)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise AppError(f"{field} must be nonblank text, at most {limit} characters.")
    return value.strip()


def page_args():
    try:
        page, size = int(request.args.get("page", "1")), int(request.args.get("size", "20"))
        if page < 1 or not 1 <= size <= 100:
            raise ValueError
        return page, size
    except ValueError as exc:
        raise AppError("page must be positive and size must be between 1 and 100.") from exc


def feed_dict(feed):
    return {"id": feed.id, "name": feed.name, "url": feed.url, "category": feed.category,
            "enabled": feed.enabled, "is_demo": feed.is_demo, "failure_count": feed.failure_count,
            "last_error": feed.last_error, "last_checked_at": iso(feed.last_checked_at),
            "last_success_at": iso(feed.last_success_at), "next_fetch_at": iso(feed.next_fetch_at)}


@pages.get("/")
def dashboard():
    return render_template("index.html")


@api.get("/health")
def health():
    with sessions()() as session:
        session.execute(text("SELECT 1"))
    return {"status": "ok"}


@api.get("/summary")
def summary():
    with sessions()() as session:
        return {"feeds": session.scalar(select(func.count()).select_from(Feed)),
                "articles": session.scalar(select(func.count()).select_from(Article)),
                "unread": session.scalar(select(func.count()).select_from(Article).where(Article.is_read.is_(False))),
                "saved": session.scalar(select(func.count()).select_from(Article).where(Article.is_saved.is_(True)))}


@api.get("/feeds")
def list_feeds():
    with sessions()() as session:
        return {"items": [feed_dict(feed) for feed in session.scalars(select(Feed).order_by(Feed.name, Feed.id))]}


@api.post("/feeds")
def add_feed():
    data = payload({"name", "url", "category"}, {"name", "url"})
    feed = Feed(name=string_field(data, "name", 120), url=feed_url(string_field(data, "url", 2048)),
                category=string_field(data, "category", 40, "General"))
    with sessions().begin() as session:
        session.add(feed)
        session.flush()
        result = feed_dict(feed)
    return jsonify(result), 201, {"Location": f"/api/feeds/{feed.id}"}


@api.get("/feeds/<int:feed_id>")
def get_feed(feed_id):
    with sessions()() as session:
        feed = session.get(Feed, feed_id)
        if not feed:
            raise NotFound("Feed not found.")
        return feed_dict(feed)


@api.patch("/feeds/<int:feed_id>")
def edit_feed(feed_id):
    data = payload({"name", "category", "enabled"})
    if not data:
        raise AppError("Provide at least one field to update.")
    with sessions().begin() as session:
        feed = session.get(Feed, feed_id)
        if not feed:
            raise NotFound("Feed not found.")
        for key, limit in (("name", 120), ("category", 40)):
            if key in data:
                setattr(feed, key, string_field(data, key, limit))
        if "enabled" in data:
            if type(data["enabled"]) is not bool:
                raise AppError("enabled must be a JSON boolean.")
            feed.enabled = data["enabled"]
            if not feed.enabled:
                feed.lease_token = feed.lease_until = None
        session.flush()
        return feed_dict(feed)


@api.post("/feeds/<int:feed_id>/refresh")
def refresh(feed_id):
    payload(set())
    result = refresh_feed(sessions(), feed_id, current_app.config["POLL_INTERVAL_SECONDS"], force=True)
    return jsonify(result), 502 if result["status"] == "failed" else 200


@api.get("/feeds/<int:feed_id>/runs")
def history(feed_id):
    page, size = page_args()
    with sessions()() as session:
        if not session.get(Feed, feed_id):
            raise NotFound("Feed not found.")
        runs = session.scalars(select(FetchRun).where(FetchRun.feed_id == feed_id)
                               .order_by(FetchRun.id.desc()).offset((page - 1) * size).limit(size + 1)).all()
        return {"page": page, "has_more": len(runs) > size, "items": [
            {"id": run.id, "status": run.status, "http_status": run.http_status, "added": run.added,
             "updated": run.updated, "skipped": run.skipped, "detail": run.detail, "finished_at": iso(run.finished_at)}
            for run in runs[:size]]}


@api.get("/articles")
def list_articles():
    page, size = page_args()
    query = select(Article, Feed.name).join(Feed, Feed.id == Article.feed_id)
    view = request.args.get("view", "all")
    if view not in {"all", "unread", "saved"}:
        raise AppError("view must be all, unread or saved.")
    if view == "unread":
        query = query.where(Article.is_read.is_(False))
    if view == "saved":
        query = query.where(Article.is_saved.is_(True))
    if request.args.get("feed_id"):
        try:
            query = query.where(Article.feed_id == int(request.args["feed_id"]))
        except ValueError as exc:
            raise AppError("feed_id must be an integer.") from exc
    term = request.args.get("q", "").strip()
    if len(term) > 100:
        raise AppError("Search text must be at most 100 characters.")
    if term:
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(or_(Article.title.ilike(f"%{escaped}%", escape="\\"),
                                Article.summary.ilike(f"%{escaped}%", escape="\\")))
    with sessions()() as session:
        rows = session.execute(query.order_by(Article.published_at.desc(), Article.id.desc())
                               .offset((page - 1) * size).limit(size + 1)).all()
        return {"page": page, "has_more": len(rows) > size, "items": [
            {"id": article.id, "feed_id": article.feed_id, "feed_name": name, "url": article.url,
             "title": article.title, "summary": article.summary, "author": article.author,
             "published_at": iso(article.published_at), "is_read": article.is_read, "is_saved": article.is_saved}
            for article, name in rows[:size]]}


@api.patch("/articles/<int:article_id>")
def article_state(article_id):
    data = payload({"is_read", "is_saved"})
    if not data or any(type(value) is not bool for value in data.values()):
        raise AppError("Provide is_read and/or is_saved as JSON booleans.")
    with sessions().begin() as session:
        article = session.get(Article, article_id)
        if not article:
            raise NotFound("Article not found.")
        for key, value in data.items():
            setattr(article, key, value)
        return {"id": article.id, "is_read": article.is_read, "is_saved": article.is_saved}
