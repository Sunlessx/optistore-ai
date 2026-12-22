import os
import shutil

import pytest
from sqlalchemy import select

from optistore.db.models import File, Scan, ScanStatus
from optistore.db.reports import duplicate_files
from optistore.services import ScanAlreadyRunningError, create_scan, perform_scan


def scan(session, location) -> Scan:
    return perform_scan(session, create_scan(session, location))


def files_by_key(session) -> dict[str, File]:
    return {file.key: file for file in session.scalars(select(File))}


def test_first_scan_records_everything(session, location):
    result = scan(session, location)

    assert result.status == ScanStatus.DONE
    assert (result.files_seen, result.files_new, result.files_hashed) == (4, 4, 2)
    files = files_by_key(session)
    assert files["plan.md"].text == "# Plan\n\nMove cold files."
    assert files["plan.md"].sha256 is None
    assert files["broken.pdf"].text_status == "failed"
    assert len(duplicate_files(session, location.id)) == 1


def test_second_scan_has_nothing_to_do(session, location):
    scan(session, location)

    result = scan(session, location)

    assert (result.files_seen, result.files_new, result.files_changed) == (4, 0, 0)
    assert result.files_hashed == 0


def test_changed_file_is_read_and_hashed_again(session, location, folder):
    scan(session, location)
    path = folder / "copy" / "report.txt"
    path.write_text("The budget is 65 000 euros.", encoding="utf-8")
    os.utime(path, (1_900_000_000, 1_900_000_000))

    result = scan(session, location)

    assert (result.files_changed, result.files_hashed) == (1, 1)
    assert "65 000" in files_by_key(session)["copy/report.txt"].text
    assert duplicate_files(session, location.id) == []


def test_missing_file_is_kept_but_marked(session, location, folder):
    scan(session, location)
    (folder / "plan.md").rename(folder.parent / "elsewhere.md")

    assert scan(session, location).files_missing == 1
    assert files_by_key(session)["plan.md"].is_present is False

    (folder.parent / "elsewhere.md").rename(folder / "plan.md")
    assert scan(session, location).files_missing == 0
    assert files_by_key(session)["plan.md"].is_present is True


def test_a_scan_that_crashes_is_recorded(session, location, folder):
    shutil.rmtree(folder)

    result = scan(session, location)

    assert result.status == ScanStatus.FAILED
    assert "StorageError" in result.error
    assert result.finished_at is not None


def test_two_scans_at_once_are_refused(session, location):
    create_scan(session, location)

    with pytest.raises(ScanAlreadyRunningError):
        create_scan(session, location)
