"""Cut long documents into pieces that a model can read."""

from dataclasses import dataclass

# Where we prefer to cut, best place first.
BREAKS = ("\n\n", "\n", ". ", " ")


@dataclass(frozen=True, slots=True)
class Chunk:
    """A piece of a document: ``document[start:start + len(text)] == text``."""

    text: str
    start: int


def chunk_text(text: str, max_chars: int = 1000, overlap: int = 150) -> list[Chunk]:
    """Cut ``text`` into chunks. Each one repeats the end of the one before."""
    if not 0 <= overlap < max_chars // 2:
        raise ValueError("overlap must be between 0 and half of max_chars")

    chunks: list[Chunk] = []
    start = 0
    while start < len(text):
        end = find_end(text, start, max_chars)
        if text[start:end].strip():
            chunks.append(Chunk(text[start:end], start))
        if end == len(text):
            break
        # Step back to create the overlap, then move to the start of a word.
        space = text.find(" ", end - overlap, end)
        start = space + 1 if space != -1 else end - overlap
    return chunks


def find_end(text: str, start: int, max_chars: int) -> int:
    """Choose where a chunk stops: at a natural break in its second half if there is one."""
    limit = start + max_chars
    if limit >= len(text):
        return len(text)
    middle = start + max_chars // 2
    for mark in BREAKS:
        position = text.rfind(mark, middle, limit)
        if position != -1:
            return position + len(mark)
    return limit
