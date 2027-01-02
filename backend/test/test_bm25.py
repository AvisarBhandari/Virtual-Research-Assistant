import pytest

from app.services.bm25 import BM25Index, stem, tokenize


@pytest.mark.parametrize("word, expected", [
    ("forecasts", "forecast"),
    ("studies", "study"),
    ("boxes", "box"),
    ("class", "class"),        # 'ss' endings are not plurals
    ("was", "was"),            # too short to touch
])
def test_light_stemming(word, expected):
    assert stem(word) == expected


def test_tokenize_lowercases_drops_stopwords_and_stems():
    assert tokenize("The Forecasts of the Breaks!") == ["forecast", "break"]


def test_the_chunk_containing_the_word_is_found():
    index = BM25Index(["oil prices rose sharply", "coffee harvest in brazil", "wheat and oil markets"])

    assert index.ranking("coffee") == [1]


def test_a_rare_word_outweighs_a_common_word():
    documents = [f"market report number {i} about the market" for i in range(5)]
    documents.append("a short note that mentions pelt once")
    index = BM25Index(documents)

    best = index.ranking("market pelt")[0]

    assert best == 5          # 'pelt' appears in 1 chunk, 'market' in 5


def test_repeating_the_word_helps():
    index = BM25Index(["pelt pelt pelt filler filler", "pelt filler filler filler filler"])

    scores = index.scores("pelt")

    assert scores[0] > scores[1]


def test_a_shorter_chunk_beats_a_longer_one_with_the_same_word_count():
    short = "pelt detects breaks"
    long = "pelt " + " ".join(f"unrelated{i}" for i in range(60))
    index = BM25Index([long, short])

    assert index.ranking("pelt")[0] == 1


def test_words_that_appear_nowhere_give_no_results():
    index = BM25Index(["oil prices", "coffee harvest"])

    assert index.ranking("quantum") == []
    assert index.scores("quantum") == [0.0, 0.0]


def test_a_question_made_only_of_stopwords_gives_no_results():
    index = BM25Index(["oil prices", "coffee harvest"])

    assert index.ranking("what is the") == []


def test_plural_and_singular_match_each_other():
    index = BM25Index(["the forecasts were stable", "nothing relevant here"])

    assert index.ranking("forecast") == [0]


def test_an_empty_index_is_fine():
    assert BM25Index([]).ranking("anything") == []


def test_ties_keep_the_original_order():
    index = BM25Index(["pelt one", "pelt two"])    # same length, same counts

    assert index.ranking("pelt") == [0, 1]