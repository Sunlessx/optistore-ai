"""Find the nearest vectors quickly."""

import faiss
import numpy as np


class VectorIndex:
    """Exact search with FAISS. Every vector carries the id of its chunk."""

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension
        self._index = faiss.IndexIDMap2(faiss.IndexFlatIP(dimension))

    def __len__(self) -> int:
        return self._index.ntotal

    def add(self, ids: list[int], vectors: np.ndarray) -> None:
        if len(ids) != len(vectors):
            raise ValueError(f"{len(ids)} ids for {len(vectors)} vectors")
        self._index.add_with_ids(vectors, np.asarray(ids, dtype=np.int64))

    def search(self, query: np.ndarray, k: int) -> list[tuple[int, float]]:
        """Return up to ``k`` pairs (id, similarity), the most similar first."""
        k = min(k, len(self))
        if k == 0:
            return []
        scores, ids = self._index.search(query, k)
        return [(int(id_), float(score)) for id_, score in zip(ids[0], scores[0], strict=True)]
