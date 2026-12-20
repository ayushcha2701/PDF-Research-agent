from app.rag.keyword import BM25, tokenize

TEXTS = [
    "dependency injection passes objects in",
    "what is the weather today",
    "the cat sat on the mat",
]


def test_tokenize_lowercases_and_drops_punctuation():
    assert tokenize("What is Dependency Injection?") == ["what", "is", "dependency", "injection"]


def test_matching_text_scores_higher_than_unrelated_text():
    bm25 = BM25(TEXTS)
    query = "dependency injection"
    assert bm25.score(query, TEXTS[0]) > bm25.score(query, TEXTS[1])


def test_text_without_query_words_scores_zero():
    bm25 = BM25(TEXTS)
    assert bm25.score("dependency injection", TEXTS[2]) == 0.0


def test_empty_text_scores_zero():
    bm25 = BM25(TEXTS)
    assert bm25.score("dependency", "") == 0.0


def test_rare_word_is_worth_more_than_common_word():
    bm25 = BM25(TEXTS)
    assert bm25.idf("dependency") > bm25.idf("the")
