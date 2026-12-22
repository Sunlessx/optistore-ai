"""Get the text out of documents, without letting a broken file stop us."""

import io
import logging
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import docx
import pypdf

from optistore.storage.base import FileInfo, StorageProvider

logger = logging.getLogger(__name__)

MAX_BYTES = 50 * 1024 * 1024  # 50 MiB


class TextStatus(StrEnum):
    """What happened when we tried to read the text of a file."""

    OK = "ok"
    EMPTY = "empty"  # opened fine, but no text: often a scanned PDF
    UNSUPPORTED = "unsupported"
    TOO_LARGE = "too_large"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Extraction:
    status: TextStatus
    text: str = ""
    error: str | None = None


def read_plain_text(content: bytes) -> str:
    """Decode text. UTF-8 first; then cp1252, the old Windows encoding."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def read_pdf(content: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(content))
    pages = [page.extract_text() for page in reader.pages]
    return "\n\n".join(pages)


def read_docx(content: bytes) -> str:
    document = docx.Document(io.BytesIO(content))
    lines = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


READERS: dict[str, Callable[[bytes], str]] = {
    ".txt": read_plain_text,
    ".md": read_plain_text,
    ".pdf": read_pdf,
    ".docx": read_docx,
}


def extract_text(provider: StorageProvider, info: FileInfo) -> Extraction:
    """Read the text of one file. This function never raises for a bad file."""
    reader = READERS.get(info.extension)
    if reader is None:
        return Extraction(TextStatus.UNSUPPORTED)
    if info.size > MAX_BYTES:
        return Extraction(TextStatus.TOO_LARGE)

    try:
        text = reader(provider.read_bytes(info.key))
    except Exception as error:  # parsers raise many different types on broken files
        logger.warning("cannot read the text of %s: %s", info.key, error)
        return Extraction(TextStatus.FAILED, error=f"{type(error).__name__}: {error}")

    text = text.replace("\x00", "").strip()
    return Extraction(TextStatus.OK if text else TextStatus.EMPTY, text)
