import pytest

from optistore.stats import folder_stats


def test_counts_files_in_subfolders(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"12345")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.TXT").write_bytes(b"123")
    (tmp_path / "sub" / "photo.jpg").write_bytes(b"1" * 100)

    stats = folder_stats(tmp_path)

    assert stats.file_count == 3
    assert stats.total_bytes == 108
    assert stats.bytes_by_extension == {".jpg": 100, ".txt": 8}
    assert list(stats.bytes_by_extension) == [".jpg", ".txt"]
    assert stats.average_bytes == 36


def test_files_without_extension_are_grouped(tmp_path):
    (tmp_path / "Makefile").write_bytes(b"all:")

    assert folder_stats(tmp_path).bytes_by_extension == {"(none)": 4}


def test_empty_folder(tmp_path):
    stats = folder_stats(tmp_path)

    assert (stats.file_count, stats.total_bytes, stats.average_bytes) == (0, 0, 0.0)


def test_missing_folder_is_an_error(tmp_path):
    with pytest.raises(NotADirectoryError):
        folder_stats(tmp_path / "nowhere")
