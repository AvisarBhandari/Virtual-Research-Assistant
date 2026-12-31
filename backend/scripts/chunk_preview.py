"""Show how a PDF is split into chunks.

Run from the backend folder:
    python -m scripts.chunk_preview path/to/paper.pdf
    python -m scripts.chunk_preview path/to/paper.pdf --show 3
"""
import argparse
import statistics
import textwrap
from collections import OrderedDict

import pymupdf

from app.services.chunking_service import chunk_pages


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview how a PDF is chunked")
    parser.add_argument("pdf")
    parser.add_argument("--show", type=int, default=2, help="how many sample chunks to print")
    args = parser.parse_args()

    with pymupdf.open(args.pdf) as doc:
        pages = [(i + 1, page.get_text()) for i, page in enumerate(doc)]

    chunks = chunk_pages(pages)
    if not chunks:
        print("No chunks. Is this a scanned PDF? Run it through the processing pipeline first.")
        return

    sizes = [c.word_count for c in chunks]
    print(f"{len(pages)} pages -> {len(chunks)} chunks")
    print(f"words per chunk: min {min(sizes)}, median {int(statistics.median(sizes))}, max {max(sizes)}")

    sections: OrderedDict[str, list[int]] = OrderedDict()
    for chunk in chunks:
        entry = sections.setdefault(chunk.section, [0, chunk.page_number])
        entry[0] += 1
    print(f"\n{len(sections)} sections (first page, chunks, title):")
    for title, (count, first_page) in sections.items():
        print(f"  p{first_page:<3} {count:3d}  {title[:80]}")

    for chunk in chunks[: args.show]:
        print(f"\n--- chunk {chunk.chunk_index} | page {chunk.page_number} | "
              f"{chunk.word_count} words | {chunk.section}")
        print(textwrap.fill(chunk.text, 100))


if __name__ == "__main__":
    main()