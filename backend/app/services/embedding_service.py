import hashlib
import math
import re
import threading

from functools import lru_cache
from typing import Protocol

from app.core.config import settings

# bge models retrieve better when the QUESTION (not the passages) starts with this.
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    model_name: str
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, dimension: int, model=None):
        self.model_name = model_name
        self.dimension = dimension
        self._model = model                 # tests pass a stub here
        self._lock = threading.Lock()       # background jobs may run in parallel threads

    def _get_model(self):
        if self._model is None:
            # Imported here, not at the top: it takes seconds and needs PyTorch,
            # and most of the app (and all tests) should work without it.
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def _encode(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            vectors = self._get_model().encode(
                texts,
                batch_size=32,
                normalize_embeddings=True,   # unit length, so cosine = dot product
                show_progress_bar=False,
            )
        result = [[float(x) for x in vector] for vector in vectors]
        for vector in result:
            if len(vector) != self.dimension:
                raise ValueError(
                    f"Model '{self.model_name}' returned {len(vector)}-dimensional vectors, "
                    f"but EMBEDDING_DIMENSION (the database column size) is {self.dimension}."
                )
        return result

    @property
    def max_tokens(self) -> int:
        """Longest text (in tokens) the model reads; anything beyond is ignored."""
        return self._get_model().max_seq_length

    def count_tokens(self, texts: list[str]) -> list[int]:
        tokenizer = self._get_model().tokenizer
        return [len(ids) for ids in tokenizer(texts, add_special_tokens=True)["input_ids"]]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts) if texts else []

    def embed_query(self, text: str) -> list[float]:
        prefix = BGE_QUERY_PREFIX if "bge" in self.model_name.lower() else ""
        return self._encode([prefix + text])[0]


class HashingEmbedder:
    """Hashes every word into one slot of a fixed-size vector.

    No download, no randomness: the same text always gives the same vector,
    and texts that share words get similar vectors. Good enough for tests and
    for trying the pipeline offline; far weaker than a real model.
    """

    def __init__(self, dimension: int):
        self.model_name = "hashing-bag-of-words"
        self.dimension = dimension

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            slot = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimension
            vector[slot] += 1.0
        length = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / length for x in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """One shared embedder per process (loading a model is slow)."""
    if settings.EMBEDDING_BACKEND == "hashing":
        return HashingEmbedder(settings.EMBEDDING_DIMENSION)
    if settings.EMBEDDING_BACKEND == "sentence-transformers":
        return SentenceTransformerEmbedder(
            settings.EMBEDDING_MODEL, settings.EMBEDDING_DIMENSION
        )
    raise ValueError(f"Unknown EMBEDDING_BACKEND: {settings.EMBEDDING_BACKEND!r}")