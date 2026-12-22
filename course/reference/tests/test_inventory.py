import hashlib
import io
import os

import pytest

from optistore.inventory.duplicates import find_duplicates
from optistore.inventory.hashing import hash_stream
from optistore.inventory.quarantine import Quarantine, QuarantineError
from optistore.storage.local import LocalProvider


@pytest.mark.parametrize("size", [0, 1, 9, 10, 11, 1000])
def test_hash_does_not_depend_on_the_chunk_size(size):
    content = bytes(index % 251 for index in range(size))

    assert hash_stream(io.BytesIO(content), chunk_size=10) == hashlib.sha256(content).hexdigest()


def write(folder, name, content, age=0):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    os.utime(path, (1_700_000_000 - age, 1_700_000_000 - age))
    return path


def test_finds_identical_files_and_keeps_the_oldest(tmp_path):
    write(tmp_path, "copy.txt", b"same content")
    write(tmp_path, "old/first.txt", b"same content", age=500)
    write(tmp_path, "other.txt", b"SAME CONTENT")
    write(tmp_path, "alone.txt", b"unique")

    report = find_duplicates(LocalProvider(tmp_path))

    (group,) = report.groups
    assert group.original.key == "old/first.txt"
    assert [copy.key for copy in group.copies] == ["copy.txt"]
    assert report.reclaimable_bytes == len(b"same content")
    assert (report.files_seen, report.files_hashed) == (4, 3)


def test_empty_files_are_not_duplicates(tmp_path):
    write(tmp_path, "a", b"")
    write(tmp_path, "b", b"")

    assert find_duplicates(LocalProvider(tmp_path)).groups == ()


def test_biggest_waste_comes_first(tmp_path):
    for name in ("s1", "s2", "s3"):
        write(tmp_path, name, b"x" * 10)
    for name in ("b1", "b2"):
        write(tmp_path, name, b"y" * 1000)

    groups = find_duplicates(LocalProvider(tmp_path)).groups

    assert [group.reclaimable_bytes for group in groups] == [1000, 20]


@pytest.fixture
def quarantine(tmp_path) -> Quarantine:
    write(tmp_path, "original.txt", b"hello", age=10)
    write(tmp_path, "sub/copy.txt", b"hello")
    return Quarantine(LocalProvider(tmp_path))


def test_quarantine_then_restore(quarantine):
    root = quarantine.provider.root

    entry = quarantine.move("sub/copy.txt", "original.txt")
    assert not (root / "sub/copy.txt").exists()
    assert (root / "original.txt").read_bytes() == b"hello"
    assert quarantine.list_entries() == [entry]

    quarantine.restore(entry.id)
    assert (root / "sub/copy.txt").read_bytes() == b"hello"
    assert quarantine.list_entries() == []


def test_quarantine_refuses_a_file_that_changed(quarantine):
    changed = quarantine.provider.root / "sub/copy.txt"
    changed.write_bytes(b"hellO")

    with pytest.raises(QuarantineError):
        quarantine.move("sub/copy.txt", "original.txt")
    assert changed.exists()


def test_quarantine_refuses_the_last_copy(quarantine):
    with pytest.raises(QuarantineError):
        quarantine.move("original.txt", "original.txt")


def test_restore_never_overwrites(quarantine):
    entry = quarantine.move("sub/copy.txt", "original.txt")
    newcomer = quarantine.provider.root / "sub/copy.txt"
    newcomer.write_bytes(b"a new file")

    with pytest.raises(QuarantineError):
        quarantine.restore(entry.id)
    assert newcomer.read_bytes() == b"a new file"


@pytest.mark.parametrize("entry_id", ["unknown", "../..", ""])
def test_unknown_entries_are_refused(quarantine, entry_id):
    with pytest.raises(QuarantineError):
        quarantine.get(entry_id)
