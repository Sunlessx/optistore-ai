"""The shape of the JSON that goes in and out of the API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["local"] = "local"
    uri: str = Field(min_length=1, description="For a local folder: its full path.")


class FromDatabase(BaseModel):
    """Base for answers that are built directly from a database object."""

    model_config = ConfigDict(from_attributes=True)


class LocationOut(FromDatabase):
    id: int
    name: str
    kind: str
    uri: str
    created_at: datetime


class ScanOut(FromDatabase):
    id: int
    location_id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    files_seen: int
    files_new: int
    files_changed: int
    files_missing: int
    files_hashed: int
    error: str | None


class FileOut(FromDatabase):
    id: int
    location_id: int
    key: str
    extension: str
    size: int
    modified_at: datetime
    text_status: str | None


class FilePage(BaseModel):
    items: list[FileOut]
    total: int
    limit: int
    offset: int


class DuplicateGroupOut(FromDatabase):
    sha256: str
    size: int
    reclaimable_bytes: int
    original: FileOut
    copies: list[FileOut]


class DuplicatesOut(BaseModel):
    groups: list[DuplicateGroupOut]
    reclaimable_bytes: int


class SearchHitOut(FromDatabase):
    file: FileOut
    score: float
    passage: str


class SearchOut(BaseModel):
    query: str
    hits: list[SearchHitOut]
    files_waiting: int
