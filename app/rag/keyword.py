"""BM25 keyword scoring: rank texts by how well their exact words match a query."""

import math  # math.log for the IDF (rarity) formula
import re  # regular expressions, used to split text into clean words
from collections import Counter  # counts items: Counter(["a", "b", "a"]) -> {"a": 2, "b": 1}


def tokenize(text: str) -> list[str]:
    """Split text into lowercase words, dropping punctuation.

    "What is dependency injection?" -> ["what", "is", "dependency", "injection"]
    """
    return re.findall(r"\w+", text.lower())


class BM25:
    """Score texts against a query using BM25.

    Built once from all texts (to learn which words are rare),
    then score() is called for each text at search time.
    """

    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1  # how fast repeated words stop adding score
        self.b = b  # how strongly long texts are penalised (0 = never, 1 = fully)

        # Every text as a list of words.
        self.docs = [tokenize(text) for text in texts]

        # Total number of texts.
        self.N = len(self.docs)

        # Average number of words per text (0 if there are no texts).
        self.avg_len = sum(len(doc) for doc in self.docs) / self.N if self.N else 0.0

        # For each word: how many TEXTS contain it (not how many times in total).
        # set(doc) removes repeats, so a text saying "injection" 3 times counts once.
        self.doc_freq = Counter()
        for doc in self.docs:
            self.doc_freq.update(set(doc))

    def idf(self, word: str) -> float:
        """Rarity weight: rare words score high, common words score near 0."""
        n = self.doc_freq.get(word, 0)
        return math.log((self.N - n + 0.5) / (n + 0.5) + 1)

    def score(self, query: str, doc_index: int) -> float:
        """BM25 score of one text (by position) for the query. Higher = better match."""
        doc = self.docs[doc_index]
        if not doc:
            return 0.0

        counts = Counter(doc)  # how many times each word appears in this text
        doc_len = len(doc)

        # ~1 for an average-length text, >1 for long texts (penalty), <1 for short ones.
        length_norm = 1 - self.b + self.b * doc_len / self.avg_len

        total = 0.0
        for word in tokenize(query):
            f = counts[word]
            if f == 0:
                continue  # word not in this text, adds nothing
            # rarity x repeat score (repeats help, but with diminishing returns)
            total += self.idf(word) * (f * (self.k1 + 1)) / (f + self.k1 * length_norm)

        return total


if __name__ == "__main__":
    texts = [
        "dependency injection passes objects in",
        "what is the weather today",
        "injection injection injection is a dependency pattern",
    ]
    query = "What is dependency injection?"

    bm25 = BM25(texts)
    print(f"Query: {query}\n")
    for i, text in enumerate(texts):
        print(f"{bm25.score(query, i):>6.3f}  {text}")
