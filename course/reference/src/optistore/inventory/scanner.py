"""Bring the database up to date with what is really in a storage."""

import logging
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from optistore.db.models import File, Scan, ScanStatus, utc_now
from optistore.inventory.extract import TextStatus, extract_text
from optistore.inventory.hashing import hash_file
from optistore.storage.base import FileInfo, StorageError, StorageProvider
from optistore.storage.factory import open_provider

logger = logging.getLogger(__name__)

BATCH_SIZE = 100


def run_scan(session: Session, scan: Scan) -> Scan:
    """Run a scan from start to finish. A crash is recorded, never hidden."""
    scan.status = ScanStatus.RUNNING
    session.commit()
    try:
        provider = open_provider(scan.location)
        to_read = sync_files(session, scan, provider)
        read_texts(session, provider, to_read)
        hash_candidates(session, scan, provider)
    except Exception as error:
        logger.exception("scan %s failed", scan.id)
        session.rollback()
        scan.status = ScanStatus.FAILED
        scan.error = f"{type(error).__name__}: {error}"
    else:
        scan.status = ScanStatus.DONE
    scan.finished_at = utc_now()
    session.commit()
    return scan


def sync_files(
    session: Session, scan: Scan, provider: StorageProvider
) -> list[tuple[File, FileInfo]]:
    """Compare the storage with the table. Return the files that are new or changed."""
    known = {
        file.key: file
        for file in session.scalars(select(File).where(File.location_id == scan.location_id))
    }
    to_read: list[tuple[File, FileInfo]] = []
    seen: set[str] = set()

    for info in provider.list_files():
        seen.add(info.key)
        file = known.get(info.key)
        if file is None:
            file = File(location_id=scan.location_id, key=info.key, extension=info.extension)
            session.add(file)
            scan.files_new += 1
        elif (file.size, file.modified_at) != (info.size, info.modified_at):
            scan.files_changed += 1
        else:
            file.is_present = True
            continue

        file.size = info.size
        file.modified_at = info.modified_at
        file.is_present = True
        file.sha256 = file.text = file.text_status = None  # the old values are out of date
        to_read.append((file, info))

    for key, file in known.items():
        if key not in seen and file.is_present:
            file.is_present = False
            scan.files_missing += 1

    scan.files_seen = len(seen)
    session.commit()
    return to_read


def read_texts(
    session: Session, provider: StorageProvider, to_read: list[tuple[File, FileInfo]]
) -> None:
    """Extract the text of the new and changed files, saving every 100 files."""
    for position, (file, info) in enumerate(to_read, start=1):
        extraction = extract_text(provider, info)
        file.text_status = extraction.status
        file.text = extraction.text if extraction.status == TextStatus.OK else None
        if position % BATCH_SIZE == 0:
            session.commit()
    session.commit()


def hash_candidates(session: Session, scan: Scan, provider: StorageProvider) -> None:
    """Hash the files that share their size with another one and have no hash yet."""
    files = list(
        session.scalars(
            select(File).where(File.location_id == scan.location_id, File.is_present, File.size > 0)
        )
    )
    files_per_size = Counter(file.size for file in files)
    for file in files:
        if files_per_size[file.size] < 2 or file.sha256 is not None:
            continue
        try:
            file.sha256 = hash_file(provider, file.key)
        except (OSError, StorageError) as error:
            logger.warning("cannot hash %s: %s", file.key, error)
            continue
        scan.files_hashed += 1
        if scan.files_hashed % BATCH_SIZE == 0:
            session.commit()
    session.commit()
