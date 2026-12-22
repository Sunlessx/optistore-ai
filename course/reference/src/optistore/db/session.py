"""Open the database."""

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


def make_engine(url: str) -> Engine:
    """Connect to the database at ``url``, for example ``sqlite:///optistore.db``."""
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _configure_sqlite)
    return engine


def _configure_sqlite(connection, _record) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")  # SQLite ignores foreign keys without this
    cursor.execute("PRAGMA journal_mode = WAL")  # readers keep working while a scan writes
    cursor.execute("PRAGMA busy_timeout = 5000")  # wait up to 5 s for a lock, then fail
    cursor.close()


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
