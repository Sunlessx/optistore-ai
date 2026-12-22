from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from optistore.api.deps import SessionDep
from optistore.api.schemas import FileOut, FilePage
from optistore.db.models import File

router = APIRouter(tags=["files"])


class FileOrder(StrEnum):
    KEY = "key"
    LARGEST = "largest"
    OLDEST = "oldest"


ORDER_BY = {
    FileOrder.KEY: (File.key, File.id),
    FileOrder.LARGEST: (File.size.desc(), File.id),
    FileOrder.OLDEST: (File.modified_at, File.id),
}


@router.get("/files")
def list_files(
    session: SessionDep,
    location_id: int | None = None,
    extension: str | None = None,
    min_size: Annotated[int, Query(ge=0)] = 0,
    order: FileOrder = FileOrder.KEY,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> FilePage:
    """List files, one page at a time."""
    conditions = [File.is_present, File.size >= min_size]
    if location_id is not None:
        conditions.append(File.location_id == location_id)
    if extension is not None:
        conditions.append(File.extension == extension.lower())

    total = session.scalar(select(func.count()).select_from(File).where(*conditions))
    page = select(File).where(*conditions).order_by(*ORDER_BY[order]).limit(limit).offset(offset)
    items = [FileOut.model_validate(file) for file in session.scalars(page)]
    return FilePage(items=items, total=total, limit=limit, offset=offset)
