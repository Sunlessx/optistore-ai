"""The contract that every kind of storage must respect."""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath
from typing import BinaryIO


class StorageError(Exception):
    """Something went wrong while talking to a storage."""


class KeyNotAllowedError(StorageError):
    """The key points outside the storage we were allowed to read."""


class KeyNotFoundError(StorageError):
    """No file has this key."""


@dataclass(frozen=True, slots=True)
class FileInfo:
    """What we know about a file without opening it."""

    key: str
    size: int
    modified_at: datetime

    @property
    def extension(self) -> str:
        return PurePosixPath(self.key).suffix.lower()


class StorageProvider(ABC):
    """Read-only access to files, wherever they live.

    A ``key`` identifies a file inside the storage. It always uses ``/``,
    on every operating system: ``"reports/2025/q3.pdf"``.
    """

    @abstractmethod
    def list_files(self) -> Iterator[FileInfo]:
        """Yield every file, one at a time."""

    @abstractmethod
    def get_info(self, key: str) -> FileInfo:
        """Describe one file, or raise ``KeyNotFoundError``."""

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Open one file for reading bytes. Use it in a ``with`` block."""

    def read_bytes(self, key: str) -> bytes:
        """Read a whole file into memory. Only for files known to be small."""
        with self.open(key) as stream:
            return stream.read()
