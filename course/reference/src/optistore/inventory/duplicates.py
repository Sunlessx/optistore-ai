"""Find files with exactly the same content."""

import logging
from collections import defaultdict
from dataclasses import dataclass

from optistore.inventory.hashing import hash_file
from optistore.storage.base import FileInfo, StorageError, StorageProvider

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    """Files that share one content. The original is the copy to keep."""

    sha256: str
    size: int
    original: FileInfo
    copies: tuple[FileInfo, ...]

    @property
    def reclaimable_bytes(self) -> int:
        return self.size * len(self.copies)


@dataclass(frozen=True, slots=True)
class DuplicateReport:
    """All the groups, plus how much work it took to find them."""

    groups: tuple[DuplicateGroup, ...]
    files_seen: int
    files_hashed: int
    unreadable: tuple[str, ...]

    @property
    def reclaimable_bytes(self) -> int:
        return sum(group.reclaimable_bytes for group in self.groups)


def keep_first(info: FileInfo) -> tuple:
    """Sort key: the oldest file first, then the shortest path, then A to Z."""
    return (info.modified_at, len(info.key), info.key)


def find_duplicates(provider: StorageProvider) -> DuplicateReport:
    """Group identical files. Only files that share a size are hashed."""
    by_size: dict[int, list[FileInfo]] = defaultdict(list)
    files_seen = 0
    for info in provider.list_files():
        files_seen += 1
        if info.size > 0:
            by_size[info.size].append(info)

    files_hashed = 0
    unreadable: list[str] = []
    by_hash: dict[str, list[FileInfo]] = defaultdict(list)
    for same_size in by_size.values():
        if len(same_size) < 2:
            continue
        for info in same_size:
            try:
                sha256 = hash_file(provider, info.key)
            except (OSError, StorageError) as error:
                logger.warning("cannot hash %s: %s", info.key, error)
                unreadable.append(info.key)
                continue
            files_hashed += 1
            by_hash[sha256].append(info)

    groups = []
    for sha256, same_content in by_hash.items():
        if len(same_content) < 2:
            continue
        original, *copies = sorted(same_content, key=keep_first)
        groups.append(DuplicateGroup(sha256, original.size, original, tuple(copies)))
    groups.sort(key=lambda group: (-group.reclaimable_bytes, group.original.key))

    return DuplicateReport(tuple(groups), files_seen, files_hashed, tuple(unreadable))
