import json
import sys

from app.core.llm_client import LLMClient
from app.rag.retriever import build_search_engine, semantic_search, keyword_search, hybrid_search, rerank_search

TOP_K = 5


def find_rank(results, expected_pages):
    """Position (1 = first) of the first result from a correct page, or None."""
    for rank, r in enumerate(results, start=1):
        if r["page"] in expected_pages:
            return rank
    return None


def main():
    questions_file = sys.argv[1] if len(sys.argv) > 1 else "app/eval/questions.json"
    with open(questions_file, encoding="utf-8") as file:
        questions = json.load(file)
    questions = [q for q in questions if q["pages"]]

    client = LLMClient()
    index, bm25 = build_search_engine(client)

    methods = {
        "embeddings": lambda q: semantic_search(q, index, client, TOP_K),
        "bm25":       lambda q: keyword_search(q, index, bm25, TOP_K),
        "hybrid":     lambda q: hybrid_search(q, index, client, bm25, TOP_K),
        "hybrid+rerank": lambda q: rerank_search(q, index, client, bm25, TOP_K),
    }

    print(f"{len(questions)} questions")
    for name, search in methods.items():
        ranks = [find_rank(search(item["question"]), item["pages"]) for item in questions]
        hit1 = sum(rank == 1 for rank in ranks)
        hit5 = sum(rank is not None for rank in ranks)
        mrr = sum(1 / rank for rank in ranks if rank) / len(ranks)
        print(f"{name:14} hit@1: {hit1}/{len(ranks)}   hit@5: {hit5}/{len(ranks)}   MRR: {mrr:.2f}")
        
    print("\nMisses with hybrid+rerank (the search the agent uses):")
    for item in questions:
        results = rerank_search(item["question"], index, client, bm25, TOP_K)
        if find_rank(results, item["pages"]) is None:
            print(item["question"], "| want:", item["pages"], "| got:", [r["page"] for r in results])    

if __name__ == "__main__":
    main()