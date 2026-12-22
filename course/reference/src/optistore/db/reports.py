"""Questions we ask the database."""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from optistore.db.models import File


@dataclass(frozen=True, slots=True)
class Totals:
    file_count: int
    total_bytes: int


@dataclass(frozen=True, slots=True)
class ExtensionUsage:
    extension: str
    file_count: int
    total_bytes: int


@dataclass(frozen=True, slots=True)
class DuplicateFiles:
    sha256: str
    size: int
    original: File
    copies: tuple[File, ...]

    @property
    def reclaimable_bytes(self) -> int:
        return self.size * len(self.copies)


def totals(session: Session) -> Totals:
    query = select(func.count(), func.coalesce(func.sum(File.size), 0)).where(File.is_present)
    file_count, total_bytes = session.execute(query).one()
    return Totals(file_count, total_bytes)


def largest_files(session: Session, limit: int = 10) -> list[File]:
    query = select(File).where(File.is_present).order_by(File.size.desc(), File.key).limit(limit)
    return list(session.scalars(query))


def usage_by_extension(session: Session) -> list[ExtensionUsage]:
    total_bytes = func.sum(File.size)
    query = (
        select(File.extension, func.count(), total_bytes)
        .where(File.is_present)
        .group_by(File.extension)
        .order_by(total_bytes.desc(), File.extension)
    )
    return [ExtensionUsage(*row) for row in session.execute(query)]


def duplicate_files(session: Session, location_id: int) -> list[DuplicateFiles]:
    """Groups of identical files in one location, biggest waste first."""
    in_location = (File.location_id == location_id, File.is_present, File.sha256.is_not(None))
    repeated = (
        select(File.sha256).where(*in_location).group_by(File.sha256).having(func.count() > 1)
    )
    query = (
        select(File)
        .where(*in_location, File.sha256.in_(repeated))
        .order_by(File.modified_at, func.length(File.key), File.key)
    )

    by_hash: dict[str, list[File]] = defaultdict(list)
    for file in session.scalars(query):
        by_hash[file.sha256].append(file)

    groups = [
        DuplicateFiles(sha256, original.size, original, tuple(copies))
        for sha256, (original, *copies) in by_hash.items()
    ]
    return sorted(groups, key=lambda group: (-group.reclaimable_bytes, group.original.key))
