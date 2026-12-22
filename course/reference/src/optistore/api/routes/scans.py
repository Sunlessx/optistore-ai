from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from sqlalchemy.orm import Session, sessionmaker

from optistore.api.deps import LocationDep, SearchDep, SessionDep
from optistore.api.schemas import ScanOut
from optistore.db.models import Scan
from optistore.search.service import SearchService
from optistore.services import ScanAlreadyRunningError, create_scan, perform_scan

router = APIRouter(tags=["scans"])


@router.post("/locations/{location_id}/scans", status_code=status.HTTP_202_ACCEPTED)
def start_scan(
    location: LocationDep,
    session: SessionDep,
    search: SearchDep,
    request: Request,
    background: BackgroundTasks,
) -> ScanOut:
    """Accept the scan and answer now; the work happens after the answer."""
    try:
        scan = create_scan(session, location)
    except ScanAlreadyRunningError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    background.add_task(scan_in_background, request.app.state.session_factory, search, scan.id)
    return ScanOut.model_validate(scan)


@router.get("/scans/{scan_id}")
def get_scan(scan_id: int, session: SessionDep) -> ScanOut:
    scan = session.get(Scan, scan_id)
    if scan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no scan with id {scan_id}")
    return ScanOut.model_validate(scan)


def scan_in_background(
    session_factory: sessionmaker[Session], search: SearchService, scan_id: int
) -> None:
    """Runs after the answer was sent, so it opens its own database session."""
    with session_factory() as session:
        perform_scan(session, session.get_one(Scan, scan_id), search)
