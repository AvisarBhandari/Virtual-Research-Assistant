"""Measure retrieval quality on a PDF with hand-written questions.

Run from the backend folder:
    python -m scripts.evaluate_retrieval paper.pdf eval/test_paper_gold.json
    python -m scripts.evaluate_retrieval paper.pdf eval/test_paper_gold.json --backend hashing
    python -m scripts.evaluate_retrieval paper.pdf eval/test_paper_gold.json --no-section-context

For every question it reports the rank of the first chunk that comes from a
correct page, for three methods: BM25 (keywords), vector (meaning) and hybrid
(both, merged with reciprocal rank fusion).
"""
import argparse
import json

import numpy as np
import pymupdf

from app.core.config import settings
from app.services import embedding_service
from app.services.bm25 import BM25Index
from app.services.chunking_service import (
    chunk_pages,
    is_boilerplate_section,
    search_text,
)
from app.services.rank_fusion import reciprocal_rank_fusion

POOL = 30                  # results each method hands to the fusion
K_VALUES = (1, 3, 5)
MODES = ("bm25", "vector", "hybrid")


def first_correct_rank(ranking: list[int], chunks, good_pages: set[int]) -> int | None:
    for rank, index in enumerate(ranking, start=1):
        if chunks[index].page_number in good_pages:
            return rank
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval on a PDF")
    parser.add_argument("pdf")
    parser.add_argument("gold")
    parser.add_argument("--backend", choices=["sentence-transformers", "hashing"])
    parser.add_argument("--no-section-context", action="store_true",
                        help="index the chunk text only, without the section title")
    args = parser.parse_args()

    if args.backend:
        settings.EMBEDDING_BACKEND = args.backend
        embedding_service.get_embedder.cache_clear()
    embedder = embedding_service.get_embedder()

    with pymupdf.open(args.pdf) as doc:
        pages = [(i + 1, page.get_text()) for i, page in enumerate(doc)]
    chunks = [c for c in chunk_pages(pages) if not is_boilerplate_section(c.section)]
    texts = [c.text if args.no_section_context else search_text(c.section, c.text) for c in chunks]

    bm25 = BM25Index(texts)
    matrix = np.array(embedder.embed_documents(texts))
    with open(args.gold) as handle:
        questions = json.load(handle)["questions"]

    context = "chunk text only" if args.no_section_context else "section title + chunk text"
    print(f"{len(chunks)} chunks | embedder: {embedder.model_name} | indexed: {context}\n")
    print(f"{'question':58s} " + " ".join(f"{m:>7s}" for m in MODES))

    ranks: dict[str, list[int | None]] = {mode: [] for mode in MODES}
    for item in questions:
        question, good_pages = item["question"], set(item["pages"])
        keyword = bm25.ranking(question)
        query_vector = np.array(embedder.embed_query(question))
        vector = [int(i) for i in np.argsort(-(matrix @ query_vector))]
        fused = [i for i, _ in reciprocal_rank_fusion([keyword[:POOL], vector[:POOL]])]
        row = {"bm25": keyword, "vector": vector, "hybrid": fused}
        cells = []
        for mode in MODES:
            rank = first_correct_rank(row[mode], chunks, good_pages)
            ranks[mode].append(rank)
            cells.append(f"{rank if rank else '-':>7}")
        print(f"{question[:57]:58s} " + " ".join(cells))

    print("\nmethod   " + " ".join(f"recall@{k}" for k in K_VALUES) + "    MRR")
    for mode in MODES:
        found = ranks[mode]
        recalls = [sum(1 for r in found if r and r <= k) / len(found) for k in K_VALUES]
        mrr = sum(1 / r for r in found if r) / len(found)
        print(f"{mode:8s} " + " ".join(f"{x:8.2f}" for x in recalls) + f"   {mrr:.3f}")


if __name__ == "__main__":
    main()