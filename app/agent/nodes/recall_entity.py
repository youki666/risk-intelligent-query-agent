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

        entity_info_map: dict[str, EntityInfo] = {}

        # 从鉴权识别的实体词出发
        entity_keywords = []
        for entity in authorized_entities:
            entity_keywords.append(entity.get("name", ""))
            entity_keywords.append(entity.get("code", ""))

        # 兜底：原始关键词 + 场景码作为检索词
        entity_keywords.extend(state["keywords"])
        if state.get("scene_code"):
            entity_keywords.append(state["scene_code"])

        for keyword in set(entity_keywords):
            if not keyword:
                continue

            # ES 全文检索（精确/模糊匹配名称、代码）
            es_results: list[EntityInfo] = await entity_es_repository.search(keyword)
            for entity_info in es_results:
                if entity_info.id not in entity_info_map:
                    entity_info_map[entity_info.id] = entity_info

            # Qdrant 语义检索（相似风控场景实体）
            try:
                embedding = await embedding_client.aembed_query(keyword)
                qdrant_results: list[EntityInfo] = await entity_qdrant_repository.search(embedding)
                for entity_info in qdrant_results:
                    if entity_info.id not in entity_info_map:
                        entity_info_map[entity_info.id] = entity_info
            except Exception as e:
                logger.warning(f"实体向量检索跳过: {e}")

        retrieved_entity_infos: list[EntityInfo] = list(entity_info_map.values())
        logger.info(f"检索到风控实体: {len(retrieved_entity_infos)} 条")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_entity_infos": retrieved_entity_infos}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
