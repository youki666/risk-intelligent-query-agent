import uuid

from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import PointStruct
from qdrant_client.models import Distance, VectorParams

from app.conf.app_config import app_config
from app.entities.entity_info import EntityInfo


def _str_to_uuid(id_str: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, id_str))


class EntityQdrantRepository:
    """风控实体向量仓储，用于黑名单/风险名单的语义检索"""
    collection_name = "risk_entity_info_collection"

    def __init__(self, client: AsyncQdrantClient):
        self.client = client

    async def ensure_collection(self):
        if not await self.client.collection_exists(self.collection_name):
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=app_config.qdrant.embedding_size, distance=Distance.COSINE
                ),
            )

    async def delete_collection(self):
        if await self.client.collection_exists(self.collection_name):
            await self.client.delete_collection(self.collection_name)

    async def upsert(
        self, ids: list[str], embeddings: list[list[float]], payloads: list[dict], batch_size: int = 10,
    ):
        points: list[PointStruct] = [
            PointStruct(id=_str_to_uuid(id), vector=embedding, payload=payload)
            for id, embedding, payload in zip(ids, embeddings, payloads)
        ]
        for i in range(0, len(points), batch_size):
            await self.client.upsert(
                collection_name=self.collection_name, points=points[i: i + batch_size]
            )

    async def search(self, embedding: list[float], score_threshold: float = 0.7, limit: int = 10) -> list[EntityInfo]:
        result = await self.client.query_points(
            collection_name=self.collection_name,
            query=embedding,
            limit=limit,
            score_threshold=score_threshold,
        )
        return [EntityInfo(**point.payload) for point in result.points]
