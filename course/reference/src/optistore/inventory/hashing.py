"""Give every file content a fingerprint."""

import hashlib
from typing import BinaryIO

from optistore.storage.base import StorageProvider

CHUNK_SIZE = 1024 * 1024  # 1 MiB


def hash_stream(stream: BinaryIO, chunk_size: int = CHUNK_SIZE) -> str:
    """Return the SHA-256 of a stream, reading it piece by piece."""
    digest = hashlib.sha256()
    while chunk := stream.read(chunk_size):
        digest.update(chunk)
    return digest.hexdigest()


def hash_file(provider: StorageProvider, key: str) -> str:
    """Return the SHA-256 of one file in a storage."""
    with provider.open(key) as stream:
        return hash_stream(stream)
