"""Turn text into vectors."""

import re
import zlib
from abc import ABC, abstractmethod

import numpy as np

DEFAULT_MODEL = "ibm-granite/granite-embedding-107m-multilingual"


def normalize(vectors: np.ndarray) -> np.ndarray:
    """Give every row a length of 1, so a dot product is a cosine similarity."""
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return (vectors / np.maximum(lengths, 1e-12)).astype(np.float32)


class Embedder(ABC):
    """Every embedder returns float32 rows of length 1."""

    name: str
    dimension: int

    @abstractmethod
    def embed_passages(self, texts: list[str]) -> np.ndarray:
        """Embed pieces of documents: one row per text."""

    @abstractmethod
    def embed_query(self, text: str) -> np.ndarray:
        """Embed what the user typed: a single row."""


class HashingEmbedder(Embedder):
    """Counts words. It knows nothing about meaning, but it is instant: ideal for tests."""

    def __init__(self, dimension: int = 256) -> None:
        self.name = f"hashing-{dimension}"
        self.dimension = dimension

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self.dimension))
        for row, text in enumerate(texts):
            for word in re.findall(r"\w+", text.lower()):
                # crc32, not hash(): Python changes hash() at every start.
                vectors[row, zlib.crc32(word.encode()) % self.dimension] += 1
        return normalize(vectors)

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_passages([text])


class SentenceTransformerEmbedder(Embedder):
    """A neural network that places texts with the same meaning close together."""

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        # Imported here because it takes several seconds, and tests never need it.
        from sentence_transformers import SentenceTransformer

        self.name = model_name
        self._model = SentenceTransformer(
            model_name, device="cpu", model_kwargs={"dtype": "float32"}
        )
        self.dimension = self._model.get_embedding_dimension()
        # Models of the E5 family were trained with these words in front of every text.
        is_e5 = "e5" in model_name.lower()
        self._query_prefix = "query: " if is_e5 else ""
        self._passage_prefix = "passage: " if is_e5 else ""

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([self._passage_prefix + text for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode([self._query_prefix + text])

    def _encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return normalize(self._model.encode(texts, batch_size=32, show_progress_bar=False))


def make_embedder(name: str) -> Embedder:
    return HashingEmbedder() if name == "hashing" else SentenceTransformerEmbedder(name)
