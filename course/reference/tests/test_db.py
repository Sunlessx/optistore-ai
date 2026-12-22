from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from optistore.db.models import File, Location
from optistore.db.reports import duplicate_files, largest_files, totals, usage_by_extension

DAY = datetime(2026, 1, 1, tzinfo=UTC)


def add_file(session, location, key, size, sha256=None, present=True, day=0):
    extension = "." + key.rsplit(".", 1)[-1]
    session.add(
        File(
            location=location,
            key=key,
            extension=extension,
            size=size,
            sha256=sha256,
            is_present=present,
            modified_at=DAY + timedelta(days=day),
        )
    )


@pytest.fixture
def filled(session, location):
    add_file(session, location, "a.pdf", 300, "h1", day=2)
    add_file(session, location, "b.pdf", 300, "h1", day=1)
    add_file(session, location, "c.txt", 50, "h2")
    add_file(session, location, "d.txt", 70)
    add_file(session, location, "gone.pdf", 300, "h1", present=False)
    session.commit()
    return session


def test_dates_come_back_in_utc(session, location):
    paris = timezone(timedelta(hours=2))
    location.created_at = datetime(2026, 7, 1, 14, 0, tzinfo=paris)
    session.commit()
    session.expire_all()

    assert location.created_at == datetime(2026, 7, 1, 12, 0, tzinfo=UTC)
    assert location.created_at.tzinfo is UTC


def test_dates_without_time_zone_are_refused(session, location):
    location.created_at = datetime(2026, 7, 1)
    with pytest.raises(StatementError):
        session.commit()


def test_a_key_is_unique_inside_a_location(session, location):
    add_file(session, location, "a.txt", 1)
    add_file(session, location, "a.txt", 2)
    with pytest.raises(IntegrityError):
        session.commit()


def test_deleting_a_location_deletes_its_rows(filled, location):
    filled.delete(location)
    filled.commit()

    assert filled.scalar(select(func.count()).select_from(File)) == 0
    assert filled.scalar(select(func.count()).select_from(Location)) == 0


def test_reports_ignore_missing_files(filled):
    assert (totals(filled).file_count, totals(filled).total_bytes) == (4, 720)


def test_totals_of_an_empty_database(session):
    assert (totals(session).file_count, totals(session).total_bytes) == (0, 0)


def test_orm_and_raw_sql_agree(filled):
    raw = filled.execute(
        text(
            """
            SELECT extension, COUNT(*), SUM(size)
            FROM files
            WHERE is_present
            GROUP BY extension
            ORDER BY SUM(size) DESC
            """
        )
    ).all()

    orm = usage_by_extension(filled)

    assert [(row.extension, row.file_count, row.total_bytes) for row in orm] == list(raw)
    assert raw == [(".pdf", 2, 600), (".txt", 2, 120)]


def test_largest_files(filled):
    assert [file.key for file in largest_files(filled, limit=3)] == ["a.pdf", "b.pdf", "d.txt"]


def test_duplicate_files_keep_the_oldest(filled, location):
    (group,) = duplicate_files(filled, location.id)

    assert group.original.key == "b.pdf"
    assert [copy.key for copy in group.copies] == ["a.pdf"]
    assert group.reclaimable_bytes == 300
