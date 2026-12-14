"""BM25 keyword scoring: rank texts by how well their exact words match a query."""

import math
import re
from collections import Counter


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
        self.k1 = k1
        self.b = b

        self.docs = []
        for text in texts:
            words = tokenize(text)
            self.docs.append(words)

        self.nums_of_chunks = len(self.docs)

        total_words = 0
        for doc in self.docs:
            total_words += len(doc)

        if self.nums_of_chunks > 0:
            self.avg_len = total_words / self.nums_of_chunks
        else:
            self.avg_len = 0.0

        self.doc_freq = Counter()
        for doc in self.docs:
            self.doc_freq.update(set(doc))

    ##get the importance of words, whether it is common or rare 
    def idf(self, word: str) -> float:
        """Rarity weight: rare words score high, common words score near 0."""
        n = self.doc_freq.get(word, 0)
        return math.log((self.nums_of_chunks - n + 0.5) / (n + 0.5) + 1)

    def score(self, query: str,text: str) -> float:
        """BM25 score of one chunk's text for the query. Higher = better match."""
        doc = tokenize(text)
        if not doc:
            return 0.0

        counts = Counter(doc)
        doc_len = len(doc)

        length_norm = 1 - self.b + self.b * doc_len / self.avg_len

        total = 0.0
        for word in tokenize(query):
            f = counts[word]
            if f == 0:
                continue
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
    for text in texts:
        print(f"{bm25.score(query, text):>6.3f}  {text}")
