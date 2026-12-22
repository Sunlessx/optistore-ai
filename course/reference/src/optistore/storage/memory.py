"""Storage in memory, for tests and demonstrations."""

import io
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import BinaryIO

from optistore.storage.base import FileInfo, KeyNotFoundError, StorageProvider


class MemoryProvider(StorageProvider):
    """A storage made of a dictionary: the keys are names, the values are contents."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    def list_files(self) -> Iterator[FileInfo]:
        for key in sorted(self.files):
            yield self.get_info(key)

    def get_info(self, key: str) -> FileInfo:
        if key not in self.files:
            raise KeyNotFoundError(f"no such file: {key!r}")
        return FileInfo(key, len(self.files[key]), datetime(2026, 1, 1, tzinfo=UTC))

    def open(self, key: str) -> BinaryIO:
        self.get_info(key)
        return io.BytesIO(self.files[key])
