import pytest

from optistore.storage.base import (
    KeyNotAllowedError,
    KeyNotFoundError,
    StorageError,
    StorageProvider,
)
from optistore.storage.local import QUARANTINE_FOLDER, LocalProvider
from optistore.storage.memory import MemoryProvider

FILES = {"a.txt": b"alpha", "docs/b.md": b"# beta", "docs/deep/c.bin": bytes(range(256))}


@pytest.fixture(params=["local", "memory"])
def provider(request, tmp_path) -> StorageProvider:
    if request.param == "memory":
        return MemoryProvider(FILES)
    for key, content in FILES.items():
        path = tmp_path / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return LocalProvider(tmp_path)


# --- The contract: these tests must pass for every provider -----------------


def test_lists_every_file_with_its_size(provider):
    found = {info.key: info.size for info in provider.list_files()}

    assert found == {key: len(content) for key, content in FILES.items()}


def test_dates_have_a_time_zone(provider):
    assert all(info.modified_at.tzinfo is not None for info in provider.list_files())


def test_reads_the_exact_bytes(provider):
    for key, content in FILES.items():
        assert provider.read_bytes(key) == content


def test_unknown_key_is_an_error(provider):
    with pytest.raises(KeyNotFoundError):
        provider.get_info("nope.txt")
    with pytest.raises(KeyNotFoundError):
        provider.open("nope.txt")


# --- Rules that only concern the local disk ---------------------------------


@pytest.mark.parametrize("key", ["../secret.txt", "docs/../../secret.txt", "a\x00b"])
def test_local_refuses_to_leave_its_folder(tmp_path, key):
    (tmp_path / "secret.txt").write_text("private")
    root = tmp_path / "files"
    root.mkdir()

    with pytest.raises(KeyNotAllowedError):
        LocalProvider(root).open(key)


def test_local_refuses_an_absolute_path(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("private")
    root = tmp_path / "files"
    root.mkdir()

    with pytest.raises(KeyNotAllowedError):
        LocalProvider(root).open(str(secret))


def test_local_refuses_a_neighbour_with_a_similar_name(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "files-secret").mkdir()
    (tmp_path / "files-secret" / "x.txt").write_text("private")

    with pytest.raises(KeyNotAllowedError):
        LocalProvider(tmp_path / "files").open("../files-secret/x.txt")


def test_local_does_not_follow_links_outside(tmp_path):
    (tmp_path / "secret.txt").write_text("private")
    root = tmp_path / "files"
    root.mkdir()
    try:
        (root / "link.txt").symlink_to(tmp_path / "secret.txt")
    except OSError:
        pytest.skip("this system does not let us create links")

    provider = LocalProvider(root)
    assert list(provider.list_files()) == []
    with pytest.raises(KeyNotAllowedError):
        provider.open("link.txt")


def test_local_ignores_the_quarantine_folder(tmp_path):
    (tmp_path / QUARANTINE_FOLDER).mkdir()
    (tmp_path / QUARANTINE_FOLDER / "old.txt").write_text("x")

    assert list(LocalProvider(tmp_path).list_files()) == []


def test_local_needs_an_existing_folder(tmp_path):
    with pytest.raises(StorageError):
        LocalProvider(tmp_path / "nowhere")
