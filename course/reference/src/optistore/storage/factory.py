"""Pick the right provider for a location."""

from optistore.db.models import Location
from optistore.storage.base import StorageError, StorageProvider
from optistore.storage.local import LocalProvider


def open_provider(location: Location) -> StorageProvider:
    if location.kind == "local":
        return LocalProvider(location.uri)
    raise StorageError(f"unknown kind of storage: {location.kind!r}")
