"""The tables of OptiStore, written as Python classes."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, TypeDecorator, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(UTC)


class UtcDateTime(TypeDecorator):
    """A date that always comes back in UTC. SQLite forgets time zones; we don't."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("refusing a date without a time zone")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        return None if value is None else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    """Every table class inherits from this one."""


class ScanStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Location(Base):
    """A place that holds files: today a local folder, later a bucket."""

    __tablename__ = "locations"
    __table_args__ = (UniqueConstraint("kind", "uri"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    kind: Mapped[str]
    uri: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)

    files: Mapped[list["File"]] = relationship(
        back_populates="location", cascade="all, delete-orphan", passive_deletes=True
    )
    scans: Mapped[list["Scan"]] = relationship(
        back_populates="location", cascade="all, delete-orphan", passive_deletes=True
    )


class Scan(Base):
    """One visit of a location, and what it found."""

    __tablename__ = "scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(default=ScanStatus.PENDING)
    started_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    files_seen: Mapped[int] = mapped_column(default=0)
    files_new: Mapped[int] = mapped_column(default=0)
    files_changed: Mapped[int] = mapped_column(default=0)
    files_missing: Mapped[int] = mapped_column(default=0)
    files_hashed: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(Text)

    location: Mapped[Location] = relationship(back_populates="scans")


class File(Base):
    """One file of a location, as we saw it last time."""

    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("location_id", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))
    key: Mapped[str]
    extension: Mapped[str] = mapped_column(index=True)
    size: Mapped[int] = mapped_column(BigInteger, index=True)  # 32 bits stop at 2 GB
    modified_at: Mapped[datetime] = mapped_column(UtcDateTime)
    sha256: Mapped[str | None] = mapped_column(index=True)
    text_status: Mapped[str | None]
    text: Mapped[str | None] = mapped_column(Text)
    is_present: Mapped[bool] = mapped_column(default=True)
    first_seen_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utc_now)

    location: Mapped[Location] = relationship(back_populates="files")


class TextChunk(Base):
    """A piece of a document, with the vector that represents its meaning."""

    __tablename__ = "text_chunks"
    __table_args__ = {"sqlite_autoincrement": True}  # never give an old id to a new chunk

    id: Mapped[int] = mapped_column(primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), index=True)
    file_modified_at: Mapped[datetime] = mapped_column(UtcDateTime)
    model: Mapped[str] = mapped_column(index=True)
    start: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    vector: Mapped[bytes]
