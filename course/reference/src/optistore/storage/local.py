"""Storage on the local disk."""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from optistore.storage.base import (
    FileInfo,
    KeyNotAllowedError,
    KeyNotFoundError,
    StorageError,
    StorageProvider,
)

logger = logging.getLogger(__name__)

QUARANTINE_FOLDER = ".optistore-quarantine"


class LocalProvider(StorageProvider):
    """Reads the files under one folder, and nothing outside it."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise StorageError(f"not a folder: {self.root}")

    def list_files(self) -> Iterator[FileInfo]:
        for folder, subfolders, names in self.root.walk():
            # Editing this list in place tells walk() what to visit, and in which order.
            subfolders[:] = sorted(name for name in subfolders if name != QUARANTINE_FOLDER)
            for name in sorted(names):
                path = folder / name
                if path.is_symlink() or not path.is_file():
                    continue
                try:
                    yield self._describe(path)
                except OSError as error:
                    logger.warning("skipping %s: %s", path, error)

    def get_info(self, key: str) -> FileInfo:
        return self._describe(self.safe_path(key))

    def open(self, key: str) -> BinaryIO:
        return self.safe_path(key).open("rb")

    def safe_path(self, key: str) -> Path:
        """Turn a key into a real path, refusing anything outside the root."""
        try:
            path = (self.root / key).resolve()
        except (OSError, ValueError) as error:
            raise KeyNotAllowedError(f"invalid key: {key!r}") from error
        if not path.is_relative_to(self.root):
            raise KeyNotAllowedError(f"outside the storage folder: {key!r}")
        if not path.is_file():
            raise KeyNotFoundError(f"no such file: {key!r}")
        return path

    def _describe(self, path: Path) -> FileInfo:
        details = path.stat()
        return FileInfo(
            key=path.relative_to(self.root).as_posix(),
            size=details.st_size,
            modified_at=datetime.fromtimestamp(details.st_mtime, tz=UTC),
        )
