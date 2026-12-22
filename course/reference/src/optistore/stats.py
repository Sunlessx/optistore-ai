"""Summarise a folder: how many files, how big, and of which types."""

import logging
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FolderStats:
    """The result of one folder summary."""

    file_count: int
    total_bytes: int
    bytes_by_extension: dict[str, int]
    unreadable: tuple[str, ...] = ()

    @property
    def average_bytes(self) -> float:
        if self.file_count == 0:
            return 0.0
        return self.total_bytes / self.file_count


def iter_files(folder: Path) -> Iterator[Path]:
    """Yield every regular file under ``folder``, one at a time."""
    if not folder.is_dir():
        raise NotADirectoryError(f"not a folder: {folder}")
    for path in folder.rglob("*"):
        if path.is_file() and not path.is_symlink():
            yield path


def folder_stats(folder: Path) -> FolderStats:
    """Count the files under ``folder``. Unreadable files are reported, not fatal."""
    file_count = 0
    total_bytes = 0
    bytes_by_extension: dict[str, int] = defaultdict(int)
    unreadable: list[str] = []

    for path in iter_files(folder):
        try:
            size = path.stat().st_size
        except OSError as error:
            logger.warning("skipping %s: %s", path, error)
            unreadable.append(str(path))
            continue
        file_count += 1
        total_bytes += size
        bytes_by_extension[path.suffix.lower() or "(none)"] += size

    largest_first = sorted(bytes_by_extension.items(), key=lambda item: (-item[1], item[0]))
    return FolderStats(file_count, total_bytes, dict(largest_first), tuple(unreadable))
