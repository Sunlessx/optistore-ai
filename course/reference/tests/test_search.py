import os

import numpy as np
import pytest
from sqlalchemy import func, select

from optistore.db.models import File, TextChunk
from optistore.search.chunking import chunk_text
from optistore.search.embeddings import HashingEmbedder
from optistore.search.index import VectorIndex
from optistore.search.service import SearchService
from optistore.services import create_scan, perform_scan

LONG_TEXT = "\n\n".join(
    f"Paragraph {number}. " + "The cost of storage grows every month. " * 6 for number in range(40)
)


# --- Chunking ---------------------------------------------------------------


@pytest.mark.parametrize("text", ["", "   \n\n  "])
def test_no_text_no_chunks(text):
    assert chunk_text(text) == []


def test_short_text_is_one_chunk():
    (chunk,) = chunk_text("One line.")

    assert (chunk.text, chunk.start) == ("One line.", 0)


@pytest.mark.parametrize("text", [LONG_TEXT, "x" * 5000, "word " * 2000])
@pytest.mark.parametrize(("max_chars", "overlap"), [(1000, 150), (300, 0), (200, 99)])
def test_chunks_cover_the_whole_text(text, max_chars, overlap):
    chunks = chunk_text(text, max_chars, overlap)

    position = 0
    for chunk in chunks:
        assert len(chunk.text) <= max_chars
        assert text[chunk.start : chunk.start + len(chunk.text)] == chunk.text
        assert chunk.start <= position, "some text was skipped"
        position = chunk.start + len(chunk.text)
    assert position == len(text)


def test_chunks_prefer_to_stop_at_a_paragraph():
    chunks = chunk_text(LONG_TEXT, max_chars=1000, overlap=100)

    assert all(chunk.text.endswith("\n\n") for chunk in chunks[:-1])


def test_an_overlap_that_is_too_big_is_refused():
    with pytest.raises(ValueError):
        chunk_text("text", max_chars=100, overlap=50)


# --- Vectors ----------------------------------------------------------------


def test_vectors_have_length_one():
    vectors = HashingEmbedder().embed_passages(["cloud storage", "cooking pasta", ""])

    assert vectors.dtype == np.float32
    assert np.linalg.norm(vectors, axis=1) == pytest.approx([1, 1, 0])


def test_index_agrees_with_numpy():
    rng = np.random.default_rng(0)
    vectors = rng.normal(size=(200, 16)).astype(np.float32)
    query = rng.normal(size=(1, 16)).astype(np.float32)
    index = VectorIndex(16)
    index.add(list(range(1000, 1200)), vectors)

    found = [id_ for id_, _ in index.search(query, k=5)]

    assert found == list(1000 + np.argsort(-(vectors @ query[0]))[:5])


def test_index_with_fewer_vectors_than_asked():
    index = VectorIndex(4)
    assert index.search(np.ones((1, 4), dtype=np.float32), k=3) == []

    index.add([7], np.ones((1, 4), dtype=np.float32))
    assert [id_ for id_, _ in index.search(np.ones((1, 4), dtype=np.float32), k=3)] == [7]


# --- The service ------------------------------------------------------------


@pytest.fixture
def search() -> SearchService:
    return SearchService(HashingEmbedder())


def scan(session, location, search):
    return perform_scan(session, create_scan(session, location), search)


def test_scan_then_search(session, location, search):
    scan(session, location, search)

    hits = search.search(session, "budget euros")

    assert {hit.file.key for hit in hits[:2]} == {"report.txt", "copy/report.txt"}
    assert "budget" in hits[0].passage
    assert hits[0].score >= hits[-1].score
    assert search.count_waiting(session) == 0


def test_each_file_appears_once(session, location, search, folder):
    (folder / "long.txt").write_text(LONG_TEXT, encoding="utf-8")
    scan(session, location, search)

    keys = [hit.file.key for hit in search.search(session, "storage cost month")]

    assert keys.count("long.txt") == 1


def test_only_new_or_changed_files_are_embedded(session, location, search, folder):
    scan(session, location, search)
    assert search.index_new_files(session) == 0

    path = folder / "plan.md"
    path.write_text("Recipe for apple pie", encoding="utf-8")
    os.utime(path, (1_900_000_000, 1_900_000_000))
    scan(session, location, search)

    assert search.search(session, "apple pie", limit=1)[0].file.key == "plan.md"
    plan = session.scalar(select(File).where(File.key == "plan.md"))
    old = select(func.count()).where(TextChunk.file_id == plan.id, TextChunk.text.contains("cold"))
    assert session.scalar(old) == 0


def test_missing_files_leave_the_results(session, location, search, folder):
    scan(session, location, search)
    (folder / "plan.md").unlink()
    scan(session, location, search)

    assert "plan.md" not in {hit.file.key for hit in search.search(session, "plan cold files")}


def test_the_best_passage_is_shown(session, location, search, folder):
    text = "The weather was nice.\n\n" * 60 + "The code of the safe is 4271."
    (folder / "diary.txt").write_text(text, encoding="utf-8")
    scan(session, location, search)

    hit = search.search(session, "code safe")[0]

    assert hit.file.key == "diary.txt"
    assert "4271" in hit.passage


def test_vectors_of_another_model_are_ignored(session, location, search):
    scan(session, location, search)

    other = SearchService(HashingEmbedder(dimension=64))
    other.refresh(session)

    assert other.search(session, "budget") == []
    assert other.count_waiting(session) == 3


def test_a_new_process_finds_the_saved_vectors(session, location, search):
    scan(session, location, search)

    restarted = SearchService(HashingEmbedder())
    restarted.refresh(session)

    assert len(restarted.search(session, "budget")) == len(search.search(session, "budget"))


def test_empty_database(session, search):
    assert search.search(session, "anything") == []
