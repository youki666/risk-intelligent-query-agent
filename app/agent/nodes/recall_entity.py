import asyncio

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.entity_info import EntityInfo


async def recall_entity(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """从黑名单/风控名单中检索相关实体（ES全文检索 + Qdrant语义检索）"""
    writer = runtime.stream_writer
    step = "召回风控实体"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        authorized_entities = state.get("authorized_entities", [])
        entity_es_repository = runtime.context["entity_es_repository"]
        entity_qdrant_repository = runtime.context["entity_qdrant_repository"]
        embedding_client = runtime.context["embedding_client"]
        cache_service = runtime.context.get("cache_service")

        # 收集所有检索关键词
        entity_keywords = []
        for entity in authorized_entities:
            entity_keywords.append(entity.get("name", ""))
            entity_keywords.append(entity.get("code", ""))
        entity_keywords.extend(state["keywords"])
        if state.get("scene_code"):
            entity_keywords.append(state["scene_code"])
        entity_keywords = [kw for kw in set(entity_keywords) if kw]

        logger.info(entity_keywords)
        logger.info("==========entity_keywords========")
        entity_info_map: dict[str, EntityInfo] = {}

        # ES 全文检索 — 所有关键词并行
        async def es_search_one(keyword):
            try:
                if cache_service:
                    return await cache_service.get_or_set(
                        cache_service._make_key("es_entity", keyword),
                        cache_service.METADATA_TTL,
                        lambda: entity_es_repository.search(keyword),
                        decoder=lambda data: [EntityInfo(**item) for item in data],
                    )
                else:
                    return await entity_es_repository.search(keyword)
            except Exception:
                return []

        es_results = await asyncio.gather(*[es_search_one(kw) for kw in entity_keywords])
        for result_list in es_results:
            for entity_info in result_list:
                if entity_info.id not in entity_info_map:
                    entity_info_map[entity_info.id] = entity_info

        # Qdrant 语义检索 — 批量 embedding + 并行检索
        try:
            embeddings = await embedding_client.aembed_documents(entity_keywords)

            async def qdrant_search_one(embedding, keyword):
                try:
                    if cache_service:
                        return await cache_service.get_or_set(
                            cache_service._make_key("qd_entity", keyword),
                            cache_service.METADATA_TTL,
                            lambda: entity_qdrant_repository.search(embedding),
                            decoder=lambda data: [EntityInfo(**item) for item in data],
                        )
                    else:
                        return await entity_qdrant_repository.search(embedding)
                except Exception:
                    return []

            qdrant_results = await asyncio.gather(
                *[qdrant_search_one(emb, kw) for emb, kw in zip(embeddings, entity_keywords)]
            )
            for result_list in qdrant_results:
                for entity_info in result_list:
                    if entity_info.id not in entity_info_map:
                        entity_info_map[entity_info.id] = entity_info
        except Exception as e:
            logger.warning(f"实体向量检索跳过: {e}")

        retrieved_entity_infos: list[EntityInfo] = list(entity_info_map.values())
        logger.info(f"检索到风控实体: {len(retrieved_entity_infos)} 条")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_entity_infos": retrieved_entity_infos}
    except Exception as e:
        logger.warning(f"{step}: 降级为空结果 ({e})")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_entity_infos": []}
