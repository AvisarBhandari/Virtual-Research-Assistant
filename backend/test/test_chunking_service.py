import pymupdf
import pytest

from pdf_helpers import make_multi_page_pdf
from app.services.chunking_service import (
    MAX_WORDS,
    MIN_WORDS,
    chunk_pages,
    heading_title,
    is_boilerplate_section,
    join_lines,
    split_sentences,
    search_text
)

VOCABULARY = (
    "market energy price shock oil wheat coffee dollar index trade crisis "
    "supply demand model data wavelet cluster regime forecast network "
    "volatility return break test sample series policy risk growth"
).split()


def sentence(i):
    """A 10-word sentence that is different for every i (and has no digits)."""
    words = [VOCABULARY[(i * 7 + j * 3) % len(VOCABULARY)] for j in range(9)]
    return " ".join(words).capitalize() + "."


def paragraph(count, start=0):
    return " ".join(sentence(i) for i in range(start, start + count))


def wrap(text, width=12):
    """Break text into short lines, the way a PDF does."""
    words = text.split()
    return [" ".join(words[i:i + width]) for i in range(0, len(words), width)]


def make_page(number, body, header="J. Smith et al.", journal="Journal of Tests 12 (2026) 101994"):
    lines = [header] + wrap(body) + [journal, str(number)]
    return number, "\n".join(lines)


# ---------- running headers, footers, page numbers ----------

def test_running_headers_footers_and_page_numbers_are_removed():
    pages = [make_page(n, paragraph(20, start=100 * n)) for n in range(1, 6)]

    chunks = chunk_pages(pages)

    assert chunks
    for chunk in chunks:
        assert "Journal of Tests" not in chunk.text
        assert "J. Smith" not in chunk.text
        assert chunk.text.rstrip().endswith(".")      # no page number glued on the end


def test_a_lone_number_in_the_middle_of_a_page_is_kept():
    # '42' looks like a page number, but it is not near the page edge.
    pages = []
    for n in range(1, 6):
        lines = ([ "J. Smith et al." ] + wrap(paragraph(8, start=100 * n))
                 + ["42"] + wrap(paragraph(8, start=100 * n + 50))
                 + ["Journal of Tests 12 (2026) 101994", str(n)])
        pages.append((n, "\n".join(lines)))

    chunks = chunk_pages(pages)

    assert all("42" in c.text.split() for c in chunks if c.page_number == 3)


def test_with_too_few_pages_nothing_is_guessed_to_be_a_header():
    pages = [make_page(n, paragraph(20, start=100 * n)) for n in (1, 2)]

    chunks = chunk_pages(pages)

    assert any("Journal of Tests" in c.text for c in chunks)


# ---------- headings and sections ----------

@pytest.mark.parametrize("line", [
    "1. Introduction",
    "2.1. Theoretical foundations of energy-agriculture linkages",
    "3.2.1. Data description",
    "4 Related Work",
    "A B S T R A C T",
    "References",
    "Conclusion",
])
def test_real_headings_are_recognised(line):
    assert heading_title(line) is not None


@pytest.mark.parametrize("line", [
    "350 US cents per pound after a visible decline from the 400–450 range",
    "0 Otherwise",
    "1. Left tail: (α1, α2) = (0.05, 0.05) capturing crash contagion",
    "2. We then compute the average of all the values.",
    "29.43 and generating a 21-day annualised volatility spike",
    "The results are shown below.",
])
def test_ordinary_lines_are_not_mistaken_for_headings(line):
    assert heading_title(line) is None


def test_section_carries_over_to_the_next_page_and_chunks_know_their_page():
    pages = [
        (1, "1. Introduction\n" + "\n".join(wrap(paragraph(15, start=0)))),
        (2, "\n".join(wrap(paragraph(15, start=200)))),
        (3, "2. Methods\n" + "\n".join(wrap(paragraph(15, start=400)))),
    ]

    chunks = chunk_pages(pages)

    by_page = {c.page_number: c.section for c in chunks}
    assert by_page[1] == "1. Introduction"
    assert by_page[2] == "1. Introduction"      # no new heading, same section
    assert by_page[3] == "2. Methods"


@pytest.mark.parametrize("section", [
    "References", "7. References", "Acknowledgments", "Acknowledgements",
    "Declaration of competing interest", "CRediT authorship contribution statement",
    "Data availability", "Funding",
])
def test_boilerplate_sections_are_recognised(section):
    assert is_boilerplate_section(section)


@pytest.mark.parametrize("section", [
    "ABSTRACT", "1. Introduction", "5. Conclusion", "Front matter",
    "3.2.1. Data description",
])
def test_content_sections_are_not_boilerplate(section):
    assert not is_boilerplate_section(section)


# ---------- hyphens and sentences ----------

def test_soft_hyphen_and_split_words_are_joined():
    assert join_lines(["the in\u00ad", "terdependencies of markets"]) == "the interdependencies of markets"
    assert join_lines(["a split inter-", "dependency here"]) == "a split interdependency here"


def test_hyphens_inside_compound_words_are_kept():
    assert join_lines(["the cost-of-", "production channel"]) == "the cost-of-production channel"


def test_a_hyphen_before_a_capital_letter_is_not_a_split_word():
    assert join_lines(["Some text-", "Capital start"]) == "Some text- Capital start"


def test_abbreviations_initials_and_decimals_do_not_end_a_sentence():
    text = (
        "Baumeister et al. [1] found little evidence. See Fig. 2 for details. "
        "C. Fatih wrote 1.5 pages. The end."
    )

    assert split_sentences(text) == [
        "Baumeister et al. [1] found little evidence.",
        "See Fig. 2 for details.",
        "C. Fatih wrote 1.5 pages.",
        "The end.",
    ]


# ---------- chunk sizes and overlap ----------

def test_long_text_becomes_sequential_chunks_within_size_limits():
    pages = [(1, "1. Introduction\n" + "\n".join(wrap(paragraph(200))))]

    chunks = chunk_pages(pages)

    assert len(chunks) > 5
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.word_count <= MAX_WORDS + MIN_WORDS for c in chunks)
    assert all(c.word_count >= MIN_WORDS for c in chunks)


def test_consecutive_chunks_share_one_sentence_of_context():
    pages = [(1, "\n".join(wrap(paragraph(200))))]

    chunks = chunk_pages(pages)

    for before, after in zip(chunks, chunks[1:]):
        assert split_sentences(before.text)[-1] == split_sentences(after.text)[0]


def test_a_huge_run_without_punctuation_is_cut_into_pieces():
    pages = [(1, "\n".join(wrap(" ".join(["word"] * 700))))]

    chunks = chunk_pages(pages)

    assert all(c.word_count <= MAX_WORDS for c in chunks)
    assert sum(c.word_count for c in chunks) == 700


def test_empty_and_blank_pages_produce_no_chunks():
    assert chunk_pages([(1, ""), (2, "   \n \n")]) == []


# ---------- with a real PDF ----------

def test_chunks_from_a_real_pdf_keep_their_page_numbers(tmp_path):
    pdf = make_multi_page_pdf(tmp_path / "paper.pdf", pages=3)
    with pymupdf.open(str(pdf)) as doc:
        pages = [(i + 1, page.get_text()) for i, page in enumerate(doc)]

    chunks = chunk_pages(pages)

    assert {c.page_number for c in chunks} == {1, 2, 3}

def test_search_text_puts_the_section_title_in_front():
    assert search_text("3.2.1. Data description", "Prices come from Yahoo.") == (
        "3.2.1. Data description. Prices come from Yahoo."
    )


def test_search_text_leaves_front_matter_alone():
    assert search_text("Front matter", "Some title page text.") == "Some title page text."

