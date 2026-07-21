from dataclasses import asdict

from elasticsearch import AsyncElasticsearch

from app.entities.entity_info import EntityInfo


class EntityESRepository:
    """风控实体全文检索仓储，用于黑名单/关注名单的精确和模糊匹配"""
    index_name = "risk_entity_index"
    index_mappings = {
        "dynamic": False,
        "properties": {
            "id": {"type": "keyword"},
            "entity_type": {"type": "keyword"},
            "entity_value": {
                "type": "text",
                "analyzer": "ik_max_word",
                "search_analyzer": "ik_max_word",
            },
            "entity_name": {
                "type": "text",
                "analyzer": "ik_max_word",
                "search_analyzer": "ik_max_word",
            },
            "risk_level": {"type": "keyword"},
            "source": {"type": "keyword"},
        },
    }

    def __init__(self, client: AsyncElasticsearch):
        self.client = client

    async def search(self, keyword: str, score_threshold: float = 0.6, limit: int = 10) -> list[EntityInfo]:
        resp = await self.client.search(
            index=self.index_name,
            query={
                "multi_match": {
                    "query": keyword,
                    "fields": ["entity_value^2", "entity_name"],
                }
            },
            size=limit,
            min_score=score_threshold,
        )
        return [EntityInfo(**hit["_source"]) for hit in resp["hits"]["hits"]]

    async def ensure_index(self):
        if not await self.client.indices.exists(index=self.index_name):
            await self.client.indices.create(index=self.index_name, mappings=self.index_mappings)

    async def delete_index(self):
        if await self.client.indices.exists(index=self.index_name):
            await self.client.indices.delete(index=self.index_name)

    async def index(self, entity_infos: list[EntityInfo], batch_size=20):
        if not entity_infos:
            return
        for i in range(0, len(entity_infos), batch_size):
            batch = entity_infos[i: i + batch_size]
            operations = []
            for entity in batch:
                operations.append({"index": {"_index": self.index_name, "_id": entity.id}})
                operations.append(asdict(entity))
            await self.client.bulk(operations=operations)
