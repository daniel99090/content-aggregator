import os

import pytest
from sqlalchemy import delete
from sqlalchemy.engine import make_url

from readdesk import create_app
from readdesk.database import migrate
from readdesk.models import Article, Feed, FetchRun


@pytest.fixture
def app(tmp_path):
    url = os.getenv("TEST_DATABASE_URL", "sqlite:///" + str(tmp_path / "test.db"))
    # PostgreSQL tests delete fixtures. Require an explicitly named test database.
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite" and not (parsed.database or "").endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must name an isolated database ending in _test.")
    application = create_app({"TESTING": True, "DATABASE_URL": url, "SEED_DEMO": False})
    migrate(application.extensions["db_engine"])
    with application.extensions["db_sessions"].begin() as session:
        for model in (FetchRun, Article, Feed):
            session.execute(delete(model))
    yield application
    application.extensions["db_engine"].dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sessions(app):
    return app.extensions["db_sessions"]


@pytest.fixture
def source(client):
    response = client.post("/api/feeds", json={"name": "Example", "url": "https://example.com/feed.xml"})
    assert response.status_code == 201
    return response.json["id"]
