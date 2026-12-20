from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct


class VectorStore:
   
    def __init__(self, index: list[dict], path: str):
        self.client = QdrantClient(path = path)
        if not self.client.collection_exists("chunks"):
            self.client.create_collection("chunks", vectors_config=VectorParams(size =768, distance = Distance.COSINE))
            points =[]
            for i, item in enumerate(index):
                payload = {k: v for k, v in item.items() if k != "embedding"}
                points.append(PointStruct(id =i, vector = item["embedding"], payload = payload))
            self.client.upsert("chunks", points = points)


    def search(self, query_vector: list[float], top_k: int = 5) -> list[dict]:

        response = self.client.query_points("chunks", query = query_vector, limit = top_k)
        result = []
        for point in response.points:
            result.append({**point.payload, "score" : point.score})
        return result
