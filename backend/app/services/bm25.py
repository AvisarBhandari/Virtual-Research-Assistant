import math
import re
from collections import Counter

K1 = 1.5     # how fast repeated words stop adding score
B = 0.75     # how strongly long chunks are penalised

STOPWORDS = frozenset("""
a about above after again all also am an and any are as at be because been before
being below between both but by can could did do does doing down during each few for
from further had has have having he her here hers him his how i if in into is it its
just me more most my no nor not now of off on once only or other our out over own
same she should so some such than that the their them then there these they this those
through to too under until up very was we were what when where which while who whom
why will with would you your
""".split())


def stem(word: str) -> str:
    """A very light plural stemmer: 'forecasts' -> 'forecast', 'breaks' -> 'break'."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(word) for word in words if word not in STOPWORDS]


class BM25Index:
    def __init__(self, documents: list[str]):
        self.tokens = [tokenize(document) for document in documents]
        self.counts = [Counter(tokens) for tokens in self.tokens]
        self.lengths = [len(tokens) for tokens in self.tokens]
        self.size = len(documents)
        self.average_length = (sum(self.lengths) / self.size) if self.size else 0.0

        document_frequency: Counter[str] = Counter()
        for counts in self.counts:
            document_frequency.update(counts.keys())
        self.idf = {
            word: math.log(1 + (self.size - n + 0.5) / (n + 0.5))
            for word, n in document_frequency.items()
        }

    def scores(self, query: str) -> list[float]:
        """One BM25 score per document (0.0 when no question word appears)."""
        query_words = set(tokenize(query))
        result = []
        for counts, length in zip(self.counts, self.lengths):
            score = 0.0
            for word in query_words:
                tf = counts.get(word, 0)
                if not tf:
                    continue
                norm = K1 * (1 - B + B * length / self.average_length)
                score += self.idf[word] * tf * (K1 + 1) / (tf + norm)
            result.append(score)
        return result

    def ranking(self, query: str) -> list[int]:
        """Document positions, best first. Documents scoring 0 are left out."""
        scores = self.scores(query)
        order = sorted(range(self.size), key=lambda i: (-scores[i], i))
        return [i for i in order if scores[i] > 0]