"""Set duplicates aside without ever deleting them."""

import json
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from optistore.inventory.hashing import hash_file
from optistore.storage.base import StorageError
from optistore.storage.local import QUARANTINE_FOLDER, LocalProvider


class QuarantineError(StorageError):
    """The move was refused because it was not safe."""


@dataclass(frozen=True, slots=True)
class QuarantineEntry:
    """The label attached to a file in quarantine."""

    id: str
    key: str
    sha256: str
    original_key: str
    moved_at: str
    restored_at: str | None = None


class Quarantine:
    """Moves copies into a hidden folder next to the files, and back."""

    def __init__(self, provider: LocalProvider) -> None:
        self.provider = provider
        self.folder = provider.root / QUARANTINE_FOLDER

    def move(self, key: str, original_key: str) -> QuarantineEntry:
        """Quarantine ``key``, a copy of ``original_key``.

        Both files are hashed again now: they may have changed since the scan.
        """
        source = self.provider.safe_path(key)
        if source == self.provider.safe_path(original_key):
            raise QuarantineError("a file is not a copy of itself")
        sha256 = hash_file(self.provider, key)
        if sha256 != hash_file(self.provider, original_key):
            raise QuarantineError(f"{key!r} is no longer identical to {original_key!r}")

        entry = QuarantineEntry(
            id=uuid4().hex,
            key=key,
            sha256=sha256,
            original_key=original_key,
            moved_at=datetime.now(UTC).isoformat(),
        )
        # The label is written before the move. If the power goes out in between,
        # we have a label without a file (harmless), never a file without a label.
        self._entry_folder(entry.id).mkdir(parents=True)
        self._save(entry)
        source.rename(self._content_path(entry.id))
        return entry

    def restore(self, entry_id: str) -> QuarantineEntry:
        """Put a file back exactly where it was."""
        entry = self.get(entry_id)
        if entry.restored_at is not None:
            raise QuarantineError("this file was already restored")
        target = self.provider.root / entry.key
        if target.exists():
            raise QuarantineError(f"another file is now at {entry.key!r}")

        target.parent.mkdir(parents=True, exist_ok=True)
        self._content_path(entry.id).rename(target)
        restored = replace(entry, restored_at=datetime.now(UTC).isoformat())
        self._save(restored)
        return restored

    def get(self, entry_id: str) -> QuarantineEntry:
        label = self._entry_folder(entry_id) / "entry.json"
        if not entry_id.isalnum() or not label.is_file():
            raise QuarantineError(f"unknown quarantine entry: {entry_id!r}")
        return QuarantineEntry(**json.loads(label.read_text(encoding="utf-8")))

    def list_entries(self) -> list[QuarantineEntry]:
        """Return the files currently in quarantine, oldest first."""
        labels = self.folder.glob("*/entry.json")
        entries = [self.get(label.parent.name) for label in labels]
        waiting = [entry for entry in entries if entry.restored_at is None]
        return sorted(waiting, key=lambda entry: entry.moved_at)

    def _entry_folder(self, entry_id: str) -> Path:
        return self.folder / entry_id

    def _content_path(self, entry_id: str) -> Path:
        return self._entry_folder(entry_id) / "content"

    def _save(self, entry: QuarantineEntry) -> None:
        label = self._entry_folder(entry.id) / "entry.json"
        label.write_text(json.dumps(asdict(entry), indent=2), encoding="utf-8")
