"""Semantic search over the files in the database."""

import logging
from dataclasses import dataclass

import numpy as np
from sqlalchemy import Select, delete, exists, func, select
from sqlalchemy.orm import Session

from optistore.db.models import File, TextChunk
from optistore.search.chunking import chunk_text
from optistore.search.embeddings import Embedder
from optistore.search.index import VectorIndex

logger = logging.getLogger(__name__)

CHUNKS_PER_RESULT = 5


@dataclass(frozen=True, slots=True)
class SearchHit:
    file: File
    score: float
    passage: str


class SearchService:
    """Keeps an index in memory. The database stays the only source of truth."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self._index = VectorIndex(embedder.dimension)

    def index_new_files(self, session: Session) -> int:
        """Embed the files that are new or changed. Return how many there were."""
        files = list(session.scalars(self._waiting_files(select(File))))
        for file in files:
            chunks = chunk_text(file.text)
            vectors = self.embedder.embed_passages([chunk.text for chunk in chunks])
            session.execute(delete(TextChunk).where(TextChunk.file_id == file.id))
            session.add_all(
                TextChunk(
                    file_id=file.id,
                    file_modified_at=file.modified_at,
                    model=self.embedder.name,
                    start=chunk.start,
                    text=chunk.text,
                    vector=vector.tobytes(),
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            )
            session.commit()
        logger.info("indexed %s files", len(files))
        self.refresh(session)
        return len(files)

    def refresh(self, session: Session) -> None:
        """Rebuild the index from the vectors saved in the database."""
        rows = session.execute(
            select(TextChunk.id, TextChunk.vector)
            .join(File, File.id == TextChunk.file_id)
            .where(File.is_present, TextChunk.model == self.embedder.name)
        ).all()
        index = VectorIndex(self.embedder.dimension)
        if rows:
            vectors = np.stack([np.frombuffer(row.vector, dtype=np.float32) for row in rows])
            index.add([row.id for row in rows], vectors)
        self._index = index  # replaced in one step: a search never sees a half-built index

    def count_waiting(self, session: Session) -> int:
        """How many files have text that is not searchable yet?"""
        return session.scalar(self._waiting_files(select(func.count()).select_from(File)))

    def search(self, session: Session, query: str, limit: int = 10) -> list[SearchHit]:
        """Return the best passage of each of the best files."""
        nearest = self._index.search(self.embedder.embed_query(query), limit * CHUNKS_PER_RESULT)
        hits: dict[int, SearchHit] = {}
        for chunk_id, score in nearest:
            chunk = session.get(TextChunk, chunk_id)
            if chunk is None or chunk.file_id in hits:
                continue  # replaced since the last refresh, or a weaker passage of the same file
            file = session.get_one(File, chunk.file_id)
            hits[file.id] = SearchHit(file, score, chunk.text.strip())
            if len(hits) == limit:
                break
        return list(hits.values())

    def _waiting_files(self, query: Select) -> Select:
        up_to_date = exists().where(
            TextChunk.file_id == File.id,
            TextChunk.model == self.embedder.name,
            TextChunk.file_modified_at == File.modified_at,
        )
        return query.where(File.is_present, File.text.is_not(None), ~up_to_date)
