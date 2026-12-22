"""The actions of OptiStore. The command line and the API both call these."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from optistore.db.models import Location, Scan, ScanStatus
from optistore.inventory.scanner import run_scan
from optistore.search.service import SearchService

UNFINISHED = (ScanStatus.PENDING, ScanStatus.RUNNING)


class ScanAlreadyRunningError(Exception):
    """Two scans of the same location at once would step on each other."""


def create_scan(session: Session, location: Location) -> Scan:
    """Write down that a scan is wanted. Nothing runs yet."""
    unfinished = select(Scan.id).where(Scan.location_id == location.id, Scan.status.in_(UNFINISHED))
    if session.scalar(unfinished) is not None:
        raise ScanAlreadyRunningError(f"a scan is already running for {location.name!r}")
    scan = Scan(location_id=location.id)
    session.add(scan)
    session.commit()
    return scan


def perform_scan(session: Session, scan: Scan, search: SearchService | None = None) -> Scan:
    """Do the work of a scan created earlier, then make the new texts searchable."""
    run_scan(session, scan)
    if search is not None and scan.status == ScanStatus.DONE:
        search.index_new_files(session)
    return scan
