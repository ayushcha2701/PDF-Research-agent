from app.core.llm_client import LLMClient
from app.rag.similarity import cosine_similarity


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

    result = []
    query_embedding = client.create_embedding("search_query: " +query)
    for item in index:

        score =  cosine_similarity(query_embedding, item["embedding"])
        result.append({**item, "score" : score})

    result.sort(key= lambda item :
                item["score"],
                reverse = True)

    return result[:top_k]


if __name__ == "__main__":
    from app.rag.loader import load_documents
    from app.rag.chunker import create_chunk

    client = LLMClient()

    document = load_documents()
    all_chunk = []

    for source, pages in document.items():
        for page in pages:
            all_chunk.extend(create_chunk(page["text"], page["page"], source))

    index = build_index(all_chunk, client)

    result = semantic_search("What is dependency injection?", index, client)

    for r in result:
        print(f"chunk_id=  {r["chunk_id"]}   score: {r["score"]}")


    

