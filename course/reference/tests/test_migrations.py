"""The migrations and the models must describe the same tables."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

ALEMBIC_INI = Path(__file__).parent.parent / "alembic.ini"


def test_migrations_match_the_models(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    monkeypatch.setenv("OPTISTORE_DATABASE_URL", url)
    config = Config(ALEMBIC_INI)

    command.upgrade(config, "head")
    command.check(config)  # fails if a model changed without a migration

    command.downgrade(config, "base")
    engine = create_engine(url)
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()
