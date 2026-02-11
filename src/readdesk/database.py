import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import sessionmaker


def database_url(instance_path: str):
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if os.getenv("DB_HOST"):
        return URL.create("postgresql+pg8000", username=os.getenv("DB_USER", "reader"),
                          password=os.getenv("DB_PASSWORD", "reader-local-dev"),
                          host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")),
                          database=os.getenv("DB_NAME", "readdesk"))
    return "sqlite:///" + str(Path(instance_path) / "readdesk.db")


def initialize_engine(app):
    url = app.config["DATABASE_URL"]
    is_sqlite = str(url).startswith("sqlite")
    engine = create_engine(url, pool_pre_ping=True,
                           connect_args={"check_same_thread": False, "timeout": 10} if is_sqlite else {})
    if is_sqlite:
        @event.listens_for(engine, "connect")
        def sqlite_options(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")
    app.extensions["db_engine"] = engine
    app.extensions["db_sessions"] = sessionmaker(engine, expire_on_commit=False)


def migrate(engine):
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
