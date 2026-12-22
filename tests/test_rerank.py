from types import SimpleNamespace

import app.rag.retriever as retriever
from app.core.config import settings


def chunk(i):
    return {"chunk_id": f"c{i}", "text": f"text {i}", "page": i, "source": "a.pdf", "score": 0.0}


class FakeReranker:
    """Gives chunk number 3 the highest score, then 1, then the rest."""

    def __init__(self):
        self.seen = None

    def rerank(self, query, texts):
        self.seen = (query, list(texts))
        order = {"text 3": 9.0, "text 1": 5.0}
        return [order.get(t, 0.0) for t in texts]


def use_fakes(monkeypatch, hybrid_result):
    calls = {}

    def fake_hybrid(query, index, client, bm25, top_k=5, k=60):
        calls["top_k"] = top_k
        return hybrid_result[:top_k]

    reranker = FakeReranker()
    monkeypatch.setattr(retriever, "hybrid_search", fake_hybrid)
    monkeypatch.setattr(retriever, "get_reranker", lambda: reranker)
    return calls, reranker


def test_rerank_search_reorders_the_candidates_and_keeps_top_k(monkeypatch):
    calls, reranker = use_fakes(monkeypatch, [chunk(i) for i in range(10)])
    result = retriever.rerank_search("q", [], None, None, top_k=2, candidates=8)
    assert [r["chunk_id"] for r in result] == ["c3", "c1"]
    assert [r["score"] for r in result] == [9.0, 5.0]
    assert calls["top_k"] == 8             # it asked hybrid search for 8 candidates
    assert len(reranker.seen[1]) == 8      # and re-scored all 8
    assert reranker.seen[0] == "q"


def test_rerank_search_always_asks_for_at_least_top_k_candidates(monkeypatch):
    calls, _ = use_fakes(monkeypatch, [chunk(i) for i in range(10)])
    retriever.rerank_search("q", [], None, None, top_k=5, candidates=2)
    assert calls["top_k"] == 5


def test_zero_candidates_turns_reranking_off(monkeypatch):
    calls, reranker = use_fakes(monkeypatch, [chunk(i) for i in range(10)])
    result = retriever.rerank_search("q", [], None, None, top_k=3, candidates=0)
    assert [r["chunk_id"] for r in result] == ["c0", "c1", "c2"]   # hybrid order, untouched
    assert reranker.seen is None


def test_one_result_is_returned_without_loading_the_reranker(monkeypatch):
    use_fakes(monkeypatch, [chunk(0)])
    monkeypatch.setattr(retriever, "get_reranker", lambda: (_ for _ in ()).throw(AssertionError("should not load")))
    assert [r["chunk_id"] for r in retriever.rerank_search("q", [], None, None, top_k=5, candidates=5)] == ["c0"]


def test_default_candidates_come_from_settings(monkeypatch):
    calls, _ = use_fakes(monkeypatch, [chunk(i) for i in range(30)])
    retriever.rerank_search("q", [], None, None, top_k=5)
    assert calls["top_k"] == max(settings.rerank_candidates, 5)
