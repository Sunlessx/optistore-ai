"""Build the web application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import update

from optistore import __version__
from optistore.api.deps import require_api_key
from optistore.api.routes import files, health, locations, scans, search
from optistore.config import Settings, get_settings
from optistore.db.models import Scan, ScanStatus, utc_now
from optistore.db.session import make_engine, make_session_factory
from optistore.search.embeddings import make_embedder
from optistore.search.service import SearchService
from optistore.storage.base import StorageError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Code before ``yield`` runs at start-up, code after it runs at shutdown."""
    with app.state.session_factory.begin() as session:
        # A scan still marked as running belongs to a process that no longer exists.
        session.execute(
            update(Scan)
            .where(Scan.status.in_([ScanStatus.PENDING, ScanStatus.RUNNING]))
            .values(status=ScanStatus.FAILED, error="interrupted", finished_at=utc_now())
        )
        app.state.search = SearchService(make_embedder(app.state.settings.embedding_model))
        app.state.search.refresh(session)
    yield
    app.state.engine.dispose()


def storage_error_handler(_request: Request, error: StorageError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=400)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="OptiStore", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.session_factory = make_session_factory(app.state.engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["X-API-Key", "Content-Type"],
    )
    app.add_exception_handler(StorageError, storage_error_handler)

    app.include_router(health.router)
    for module in (locations, scans, files, search):
        app.include_router(module.router, dependencies=[Depends(require_api_key)])
    return app
