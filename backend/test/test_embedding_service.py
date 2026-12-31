import math

import pytest

from app.core.config import settings
from app.services import embedding_service
from app.services.embedding_service import (
    BGE_QUERY_PREFIX,
    HashingEmbedder,
    SentenceTransformerEmbedder,
    get_embedder,
)


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))   # vectors are unit length


class StubModel:
    """Stands in for a SentenceTransformer so no model is downloaded."""

    max_seq_length = 512

    def __init__(self, dimension):
        self.dimension = dimension
        self.calls = []

    def tokenizer(self, texts, add_special_tokens=True):
        # one "token" per word, plus the two special tokens
        return {"input_ids": [[0] * (len(t.split()) + 2) for t in texts]}

    def encode(self, texts, **options):
        self.calls.append((list(texts), options))
        return [[0.1] * self.dimension for _ in texts]


# ---------- the offline embedder ----------

def test_hashing_embedder_is_deterministic_and_unit_length():
    embedder = HashingEmbedder(384)

    first = embedder.embed_query("oil prices and the dollar")
    second = embedder.embed_query("oil prices and the dollar")

    assert first == second
    assert len(first) == 384
    assert math.isclose(math.sqrt(sum(x * x for x in first)), 1.0, rel_tol=1e-9)


def test_texts_that_share_words_are_closer():
    embedder = HashingEmbedder(384)
    question = embedder.embed_query("how do oil prices affect wheat")
    related, unrelated = embedder.embed_documents([
        "oil prices affect the price of wheat",
        "the committee met on tuesday to approve the budget",
    ])

    assert cosine(question, related) > cosine(question, unrelated)


# ---------- the real embedder, with a stub model ----------

def test_bge_queries_get_the_instruction_prefix_but_passages_do_not():
    model = StubModel(384)
    embedder = SentenceTransformerEmbedder("BAAI/bge-small-en-v1.5", 384, model=model)

    embedder.embed_documents(["a passage"])
    embedder.embed_query("a question")

    assert model.calls[0][0] == ["a passage"]
    assert model.calls[1][0] == [BGE_QUERY_PREFIX + "a question"]


def test_models_without_bge_in_the_name_get_no_prefix():
    model = StubModel(384)
    embedder = SentenceTransformerEmbedder("some/other-model", 384, model=model)

    embedder.embed_query("a question")

    assert model.calls[0][0] == ["a question"]


def test_vectors_are_requested_normalised():
    model = StubModel(384)
    embedder = SentenceTransformerEmbedder("some/model", 384, model=model)

    embedder.embed_documents(["x"])

    assert model.calls[0][1]["normalize_embeddings"] is True


def test_no_texts_means_no_model_call():
    model = StubModel(384)
    embedder = SentenceTransformerEmbedder("some/model", 384, model=model)

    assert embedder.embed_documents([]) == []
    assert model.calls == []


def test_a_model_with_the_wrong_dimension_is_rejected():
    model = StubModel(768)                       # database column expects 384
    embedder = SentenceTransformerEmbedder("some/model", 384, model=model)

    with pytest.raises(ValueError, match="768.*384"):
        embedder.embed_documents(["x"])


def test_token_limit_and_token_counts_come_from_the_model():
    embedder = SentenceTransformerEmbedder("some/model", 384, model=StubModel(384))

    assert embedder.max_tokens == 512
    assert embedder.count_tokens(["one two three", "a b"]) == [5, 4]


# ---------- choosing the embedder ----------

def test_get_embedder_follows_the_settings():
    embedder = get_embedder()           # conftest sets the backend to "hashing"

    assert isinstance(embedder, HashingEmbedder)
    assert embedder.dimension == settings.EMBEDDING_DIMENSION


def test_unknown_backend_is_an_error(monkeypatch):
    monkeypatch.setattr(settings, "EMBEDDING_BACKEND", "magic")
    embedding_service.get_embedder.cache_clear()

    with pytest.raises(ValueError, match="magic"):
        get_embedder()