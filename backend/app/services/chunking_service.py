import math
import re

from collections import Counter
from dataclasses import dataclass

TARGET_WORDS = 180          # a chunk is closed once it reaches this size
MAX_WORDS = 210             # a chunk is never started beyond this size
MIN_WORDS = 40              # a smaller leftover is merged into the previous chunk
MIN_WORDS_TO_KEEP = 5       # fragments smaller than this are noise
OVERLAP_SENTENCES = 1       # sentences repeated at the start of the next chunk

EDGE_LINES = 3              # running headers/footers sit in the first/last 3 lines
REPEAT_RATIO = 0.5          # ...and repeat on at least half of the pages
MIN_PAGES_FOR_EDGE_CLEANING = 3

DEFAULT_SECTION = "Front matter"

KNOWN_HEADINGS = {
    "abstract", "introduction", "background", "related work",
    "literature review", "methodology", "methods", "materials and methods",
    "results", "results and discussion", "discussion", "conclusion",
    "conclusions", "references", "bibliography", "acknowledgments",
    "acknowledgements", "appendix", "data availability",
    "declaration of competing interest",
    "credit authorship contribution statement",
}

ABBREVIATIONS = {
    "al", "e.g", "i.e", "fig", "figs", "eq", "eqs", "vs", "etc", "no",
    "dr", "prof", "approx", "cf", "ref", "sec", "ch", "tab", "ed", "eds",
}

# Section numbers run 1..99 ("3.2.1." or "3"); this rejects "350 US cents..." and "0 Otherwise".
_NUMBERED_HEADING = re.compile(
    r"^[1-9]\d?(?:\.\d+){0,3}\.?\s+[A-Z][\w ,:;&()/'’\-–—]{2,90}$"
)
_SPACED_LETTERS = re.compile(r"^(?:[A-Z] ){2,}[A-Z]$")      # "A B S T R A C T"
_SENTENCE_END = re.compile(r"[.!?][\"')\]]*\s+(?=[A-Z0-9\[(\"“])")


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page_number: int
    section: str
    text: str
    word_count: int


# 1. running headers and footers 

def _normalize_edge(line: str) -> str:
    """Collapse spaces and replace digits, so '12' and '13' look the same."""
    return re.sub(r"\d+", "#", " ".join(line.split()))


def find_repeated_edge_lines(pages_lines: list[list[str]]) -> set[str]:
    """Lines near the top/bottom of many pages are headers, footers or page numbers."""
    if len(pages_lines) < MIN_PAGES_FOR_EDGE_CLEANING:
        return set()

    counts: Counter[str] = Counter()
    for lines in pages_lines:
        edge = {
            _normalize_edge(line)
            for line in lines[:EDGE_LINES] + lines[-EDGE_LINES:]
        }
        edge.discard("")
        counts.update(edge)

    needed = math.ceil(len(pages_lines) * REPEAT_RATIO)
    return {line for line, count in counts.items() if count >= needed}


def strip_edge_lines(lines: list[str], repeated: set[str]) -> list[str]:
    """Remove repeated lines, but only inside the edge zone of the page.

    A lone '2' in the middle of a page is probably a table cell, not a page number.
    """
    last = len(lines) - 1
    kept = []
    for i, line in enumerate(lines):
        in_edge_zone = i < EDGE_LINES or i > last - EDGE_LINES
        if in_edge_zone and _normalize_edge(line) in repeated:
            continue
        kept.append(line)
    return kept


# 2. section headings 

def heading_title(line: str) -> str | None:
    """Return the heading text if this line looks like a section heading."""
    text = " ".join(line.split())
    if not text or len(text) > 100:
        return None
    if _SPACED_LETTERS.match(text):
        text = text.replace(" ", "")
    if text.lower().rstrip(":") in KNOWN_HEADINGS:
        return text
    if (
        _NUMBERED_HEADING.match(text)
        and not text.endswith((".", ",", ";"))
        and len(text.split()) <= 14
    ):
        return text
    return None

def _section_name(section: str) -> str:
    """'7. References' -> 'references'."""
    return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", section.lower())


def is_reference_section(section: str) -> bool:
    """True for 'References', '7. References', 'Bibliography'."""
    return _section_name(section).startswith(("references", "bibliography"))


# Sections that say little about the paper's content but mention "this paper",
# "the authors", "contribution"... and would wrongly match many questions.
BOILERPLATE_PREFIXES = (
    "references", "bibliography", "acknowledg", "declaration of",
    "conflict of interest", "conflicts of interest", "competing interest",
    "credit authorship", "author contribution", "funding", "data availability",
)


def is_boilerplate_section(section: str) -> bool:
    return _section_name(section).startswith(BOILERPLATE_PREFIXES)

# 3. lines -> text

def join_lines(lines: list[str]) -> str:
    """Join the hard-wrapped lines of a PDF into running text.

    PyMuPDF marks a hyphenated line break with an invisible soft hyphen
    (U+00AD). An ordinary '-' at the end of a line is ambiguous, so we only
    drop it when the word does not already contain a hyphen ('cost-of-' stays).
    """
    cleaned = [" ".join(line.split()) for line in lines]
    cleaned = [line for line in cleaned if line]

    out = ""
    for i, line in enumerate(cleaned):
        following = cleaned[i + 1] if i + 1 < len(cleaned) else ""
        if line.endswith("\u00ad"):
            out += line[:-1]
        elif line.endswith("-") and following[:1].islower():
            if "-" in line.split()[-1][:-1]:
                out += line            # a compound word: keep its hyphen
            else:
                out += line[:-1]       # a split word: glue the halves together
        else:
            out += line + " "
    return out.strip()


# 4. text -> sentences

def split_sentences(text: str) -> list[str]:
    sentences = []
    start = 0
    for match in _SENTENCE_END.finditer(text):
        end = match.start() + len(match.group().rstrip())
        candidate = text[start:end]
        last_word = candidate.split()[-1]
        bare = last_word.rstrip(".!?\"')]").lower()
        is_abbreviation = bare in ABBREVIATIONS
        is_initial = len(bare) == 1 and last_word[0].isupper()   # "C." in "C. Fatih"
        if is_abbreviation or is_initial:
            continue
        sentences.append(candidate.strip())
        start = match.end()
    rest = text[start:].strip()
    if rest:
        sentences.append(rest)
    return sentences


# 5. sentences -> chunks 

def _words(sentence: str) -> int:
    return len(sentence.split())


def pack_sentences(sentences: list[str]) -> list[str]:
    # A "sentence" longer than MAX_WORDS (a table dump, say) is cut by words.
    pieces = []
    for sentence in sentences:
        words = sentence.split()
        if len(words) <= MAX_WORDS:
            pieces.append(sentence)
        else:
            for i in range(0, len(words), TARGET_WORDS):
                pieces.append(" ".join(words[i:i + TARGET_WORDS]))

    chunks: list[list[str]] = []
    current: list[str] = []
    fresh = 0       # sentences in `current` that are not overlap from the last chunk
    count = 0       # words in `current`

    for sentence in pieces:
        size = _words(sentence)
        full = count >= TARGET_WORDS
        too_big = count + size > MAX_WORDS and count >= MIN_WORDS
        if current and fresh and (full or too_big):
            chunks.append(current)
            overlap = current[-OVERLAP_SENTENCES:] if OVERLAP_SENTENCES else []
            if sum(_words(s) for s in overlap) > TARGET_WORDS // 2:
                overlap = []
            current, fresh = list(overlap), 0
            count = sum(_words(s) for s in current)
        current.append(sentence)
        fresh += 1
        count += size

    if fresh:
        fresh_sentences = current[len(current) - fresh:]
        fresh_words = sum(_words(s) for s in fresh_sentences)
        if chunks and fresh_words < MIN_WORDS:
            chunks[-1] = chunks[-1] + fresh_sentences     # merge a small leftover
        else:
            chunks.append(current)

    texts = [" ".join(sentences_) for sentences_ in chunks]
    return [t for t in texts if _words(t) >= MIN_WORDS_TO_KEEP]


# 6. the whole pipeline 

def chunk_pages(pages: list[tuple[int, str]]) -> list[TextChunk]:
    """pages: [(page_number, text), ...]  ->  chunks in reading order."""
    pages = sorted(pages, key=lambda item: item[0])
    pages_lines = [text.splitlines() for _, text in pages]
    repeated = find_repeated_edge_lines(pages_lines)

    chunks: list[TextChunk] = []
    section = DEFAULT_SECTION           # carries over from page to page
    index = 0

    for (page_number, _), lines in zip(pages, pages_lines):
        lines = strip_edge_lines(lines, repeated)

        segments: list[tuple[str, list[str]]] = []
        body: list[str] = []
        for line in lines:
            title = heading_title(line)
            if title:
                if body:
                    segments.append((section, body))
                section, body = title, []
            else:
                body.append(line)
        if body:
            segments.append((section, body))

        for segment_section, segment_lines in segments:
            text = join_lines(segment_lines)
            for chunk_text in pack_sentences(split_sentences(text)):
                chunks.append(
                    TextChunk(
                        chunk_index=index,
                        page_number=page_number,
                        section=segment_section,
                        text=chunk_text,
                        word_count=_words(chunk_text),
                    )
                )
                index += 1
    return chunks

def search_text(section: str, text: str) -> str:
    """The text we index for search: the section title followed by the chunk.

    A chunk from '3.2.1. Data description' says little about 'data' by itself;
    the title carries that meaning. The stored chunk text stays clean.
    """
    if section == DEFAULT_SECTION:
        return text
    return f"{section}. {text}"

