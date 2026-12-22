from app.core.llm_client import LLMClient
from app.core.config import settings
from app.rag.similarity import cosine_similarity
from app.rag.keyword import BM25
from app.rag.loader import load_documents
from app.rag.chunker import create_chunk
from pathlib import Path
from pypdf import PdfReader
from app.rag.vector_store import VectorStore
import json


folder_path = Path(settings.data_dir) / "index.json"
vector_store = None

def build_index(chunks : list[dict], client: LLMClient) -> list[dict]:

    index= []

    for chunk in chunks:
        # "search_document: " is a label nomic-embed-text was trained with.
        # It tells the model "this is stored text", so questions match their answers
        # instead of other similar-looking questions. Questions get "search_query: ".
        # Optional: search still works without it, just with lower ranking quality.
        # If you drop it, drop "search_query: " too, so both sides stay consistent.
        chunk_embed = client.create_embedding("search_document: " + chunk["text"])
        index.append({**chunk, "embedding" : chunk_embed})

    return index

def semantic_search(query: str, index: list[dict], client: LLMClient, top_k: int=5):

    query_embedding = client.create_embedding("search_query: " +query)
    return vector_store.search(query_embedding, top_k)
    


def keyword_search(query: str, index: list[dict], bm25: BM25, top_k : int = 5) -> list[dict]:

    result= []

    for item in index:

        score = bm25.score(query, item["text"])
        result.append({**item, "score" : score})

    result.sort(
        key = lambda item:
        item["score"],
        reverse = True
    )

    return result[:top_k]


def hybrid_search(query: str, index: list[dict], client : LLMClient, 
                  bm25: BM25, top_k: int =5, k: int = 60):

    smeantic = semantic_search(query, index, client, top_k*2)
    keyword = keyword_search(query, index, bm25, top_k*2)

    rrf_scores = {}
    chunks= {}
    rank=1
    for items in smeantic:
        chunks_id = items["chunk_id"]
        rrf_scores[chunks_id] = rrf_scores.get(chunks_id,0)+1/(k+rank)
        rank+=1
        chunks[chunks_id] = items

    rank =1
    for items in keyword:
            chunks_id = items["chunk_id"]
            rrf_scores[chunks_id] = rrf_scores.get(chunks_id,0)+1/(k+rank)
            rank+=1
            chunks[chunks_id] = items

    result =[]

    for chunk_id, score in rrf_scores.items():
        result.append({**chunks[chunk_id], "score": score})

    result.sort(key = lambda item:
                item["score"],
                reverse = True)

    return result[:top_k]


_reranker = None


def get_reranker():
    """Load the cross-encoder once, the first time it is needed (the model downloads on first use)."""
    global _reranker
    if _reranker is None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        _reranker = TextCrossEncoder(model_name=settings.rerank_model)
    return _reranker


def rerank_search(query: str, index: list[dict], client: LLMClient, bm25: BM25,
                  top_k: int = 5, candidates: int | None = None) -> list[dict]:
    """Hybrid search for `candidates` chunks, then a cross-encoder re-scores each (question, chunk)
    pair together and the best `top_k` are returned. `score` is the cross-encoder score."""
    candidates = settings.rerank_candidates if candidates is None else candidates
    if candidates <= 0:
        return hybrid_search(query, index, client, bm25, top_k)

    found = hybrid_search(query, index, client, bm25, max(candidates, top_k))
    if len(found) <= 1:
        return found[:top_k]

    scores = list(get_reranker().rerank(query, [item["text"] for item in found]))
    order = sorted(range(len(found)), key=lambda i: scores[i], reverse=True)
    return [{**found[i], "score": float(scores[i])} for i in order[:top_k]]


def build_search_engine(client: LLMClient) -> tuple[list[dict], BM25]:

    if folder_path.exists():
        with open(folder_path, "r", encoding="utf-8") as file:
           index = json.load(file)

    else: 
        document = load_documents()
        all_chunk = []
        for source, items in document.items():
           for item in items:
               all_chunk.extend (create_chunk(item["text"], item["page"], source ))
     
        index = build_index(all_chunk, client)
        folder_path.parent.mkdir(parents=True, exist_ok=True)
        with open(folder_path, "w", encoding="utf-8") as file:
            json.dump(index, file)
    global vector_store
    vector_store = VectorStore(index, str(folder_path.parent/ "qdrant")) 
    bm25 = BM25([item["text"] for item in index])   

    return index, bm25



if __name__ == "__main__":

    client = LLMClient()
    query = "What is dependency injection?"
    index, bm25 = build_search_engine(client)
    semantic = semantic_search(query, index, client)
    keyword = keyword_search(query, index, bm25)
    hybrid = hybrid_search(query, index,client,bm25)

    print("----------Semantic Search-----------")
    for item in semantic:
        print(f"{item["chunk_id"]} : {item["score"]}")
    print("----------Keyword Search------------")
    for item in keyword:
            print(f"{item["chunk_id"]} : {item["score"]}")
    print("----------Hybrid Search-------------")
    for item in hybrid:
            print(f"{item["chunk_id"]} : {item["score"]}")





    

