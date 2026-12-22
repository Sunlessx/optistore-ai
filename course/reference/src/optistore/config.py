"""Settings, read from environment variables or a ``.env`` file."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Each field can be set with ``OPTISTORE_<NAME>``."""

    model_config = SettingsConfigDict(env_prefix="OPTISTORE_", env_file=".env", extra="ignore")

    api_key: SecretStr  # no default on purpose: the API refuses to start without one
    database_url: str = "sqlite:///optistore.db"
    allowed_roots: list[Path] = []
    cors_origins: list[str] = []
    embedding_model: str = "ibm-granite/granite-embedding-107m-multilingual"


@lru_cache
def get_settings() -> Settings:
    return Settings()
