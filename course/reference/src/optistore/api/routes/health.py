from fastapi import APIRouter
from sqlalchemy import text

from optistore import __version__
from optistore.api.deps import SessionDep

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: SessionDep) -> dict[str, str]:
    """Is the API alive, and can it reach its database?"""
    session.execute(text("SELECT 1"))
    return {"status": "ok", "version": __version__}
