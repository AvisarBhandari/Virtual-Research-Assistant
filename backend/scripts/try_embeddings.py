"""Try embeddings on a PDF: chunk it, embed the chunks, ask a question.

Run from the backend folder:
    python -m scripts.try_embeddings paper.pdf "<question>"
    python -m scripts.try_embeddings paper.pdf "..." --backend hashing   # offline, no download

With the real model the first run downloads it (about 130 MB) into ~/.cache/huggingface.
"""
import argparse
import textwrap
import time

import numpy as np
import pymupdf

from app.core.config import settings
from app.services import embedding_service
from app.services.chunking_service import chunk_pages, is_boilerplate_section


def report_token_limit(embedder, chunks) -> None:
    """Chunks longer than the model's limit are silently cut when embedded."""
    if not hasattr(embedder, "max_tokens"):
        return
    limit = embedder.max_tokens
    counts = embedder.count_tokens([c.text for c in chunks])
    too_long = sum(1 for n in counts if n > limit)
    print(f"model reads at most {limit} tokens per chunk; "
          f"your chunks: longest {max(counts)}, median {int(np.median(counts))}, "
          f"{too_long} of {len(counts)} are over the limit")
    if too_long:
        print("  -> lower TARGET_WORDS/MAX_WORDS in chunking_service.py or pick a model with a longer limit")


def main() -> None:
    parser = argparse.ArgumentParser(description="Embed a PDF and ask it a question")
    parser.add_argument("pdf")
    parser.add_argument("question")
    parser.add_argument("--backend", choices=["sentence-transformers", "hashing"])
    parser.add_argument("--top", type=int, default=3)
    args = parser.parse_args()

    if args.backend:
        settings.EMBEDDING_BACKEND = args.backend
        embedding_service.get_embedder.cache_clear()
    embedder = embedding_service.get_embedder()

    with pymupdf.open(args.pdf) as doc:
        pages = [(i + 1, page.get_text()) for i, page in enumerate(doc)]
    chunks = [c for c in chunk_pages(pages) if not is_boilerplate_section(c.section)]
    print(f"{len(chunks)} chunks (reference list excluded) | embedder: {embedder.model_name}")
    report_token_limit(embedder, chunks)

    started = time.time()
    matrix = np.array(embedder.embed_documents([c.text for c in chunks]))
    print(f"embedded {len(chunks)} chunks in {time.time() - started:.1f}s")

    question = np.array(embedder.embed_query(args.question))
    scores = matrix @ question               # vectors are unit length: dot product = cosine
    print(f"\nQuestion: {args.question}")
    for rank, i in enumerate(np.argsort(-scores)[: args.top], start=1):
        chunk = chunks[i]
        print(f"\n#{rank}  score {scores[i]:.3f} | page {chunk.page_number} | {chunk.section[:60]}")
        print(textwrap.fill(chunk.text[:400] + ("..." if len(chunk.text) > 400 else ""), 100))


if __name__ == "__main__":
    main()