"""Alembic runs this file to know which database to change, and towards what."""

import os

from alembic import context

from optistore.db.models import Base, UtcDateTime
from optistore.db.session import make_engine

DEFAULT_URL = "sqlite:///optistore.db"


def render_item(kind: str, item: object, _context) -> str | bool:
    """Write our custom date type as a plain DateTime, so migrations never import our code."""
    if kind == "type" and isinstance(item, UtcDateTime):
        return "sa.DateTime()"
    return False


def run_migrations() -> None:
    url = context.config.get_main_option("sqlalchemy.url") or os.environ.get(
        "OPTISTORE_DATABASE_URL", DEFAULT_URL
    )
    engine = make_engine(url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            render_item=render_item,
            render_as_batch=True,  # SQLite cannot alter most things; batch mode rebuilds the table
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
