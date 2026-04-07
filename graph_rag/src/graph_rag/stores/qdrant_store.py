import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from graph_rag.config import get_settings


class QdrantStore:
    def __init__(self) -> None:
        cfg = get_settings()
        self.collection = cfg.qdrant_collection
        self.client = QdrantClient(url=cfg.qdrant_url, api_key=cfg.qdrant_api_key)

    def ensure_collection(self, vector_size: int = 1024) -> None:
        exists = self.client.collection_exists(collection_name=self.collection)
        if exists:
            return
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=qmodels.VectorParams(size=vector_size, distance=qmodels.Distance.COSINE),
        )

    def upsert_points(self, points: list[qmodels.PointStruct]) -> None:
        if not points:
            return
        self.client.upsert(collection_name=self.collection, points=points)

    def search(self, query_vector: list[float], limit: int = 5):
        if hasattr(self.client, "search"):
            return self.client.search(
                collection_name=self.collection,
                query_vector=query_vector,
                limit=limit,
                with_payload=True,
                with_vectors=False,
            )

        response = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return response.points

    @staticmethod
    def point(point_id: str, vector: list[float], payload: dict) -> qmodels.PointStruct:
        # Qdrant accepts only uint or UUID as point IDs.
        qdrant_id = str(uuid.uuid5(uuid.NAMESPACE_URL, point_id))
        return qmodels.PointStruct(id=qdrant_id, vector=vector, payload=payload)
