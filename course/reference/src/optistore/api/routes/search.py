from typing import Annotated

from fastapi import APIRouter, Query

from optistore.api.deps import SearchDep, SessionDep
from optistore.api.schemas import SearchHitOut, SearchOut

router = APIRouter(tags=["search"])


@router.get("/search")
def search_files(
    session: SessionDep,
    search: SearchDep,
    q: Annotated[str, Query(min_length=2, max_length=500)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> SearchOut:
    """Find files by meaning, in French or in English."""
    hits = search.search(session, q, limit)
    return SearchOut(
        query=q,
        hits=[SearchHitOut.model_validate(hit) for hit in hits],
        files_waiting=search.count_waiting(session),
    )
