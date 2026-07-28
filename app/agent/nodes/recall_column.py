import asyncio

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.column_info import ColumnInfo
from app.prompt.prompt_loader import load_prompt


async def recall_column(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "召回字段信息"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        keywords = state["keywords"]
        query = state["query"]
        column_qdrant_repository = runtime.context["column_qdrant_repository"]
        embedding_client = runtime.context["embedding_client"]
        cache_service = runtime.context.get("cache_service")

        # LLM 关键词扩展
        prompt = PromptTemplate(
            template=load_prompt("extend_keywords_for_column_recall"),
            input_variables=["query"],
        )
        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser
        logger.info(cache_service.available)
        logger.info("cache_service============")
        if cache_service:
            result = await cache_service.get_or_set(
                cache_service._make_key("llm_col_kw", query),
                cache_service.METADATA_TTL,
                lambda: chain.ainvoke({"query": query}),
            )
            logger.info("cache_service used============")
        else:
            result = await chain.ainvoke({"query": query})
        keywords = list(set(keywords + result))

        # 批量 embedding + 并行检索
        embeddings = await embedding_client.aembed_documents(keywords)

        async def search_one(embedding, keyword):
            try:
                if cache_service:
                    return await cache_service.get_or_set(
                        cache_service._make_key("col_search", keyword),
                        cache_service.METADATA_TTL,
                        lambda: column_qdrant_repository.search(embedding),
                        decoder=lambda data: [ColumnInfo(**item) for item in data],
                    )
                else:
                    return await column_qdrant_repository.search(embedding)
            except Exception:
                return []

        results = await asyncio.gather(
            *[search_one(emb, kw) for emb, kw in zip(embeddings, keywords)]
        )

        column_info_map: dict[str, ColumnInfo] = {}
        for column_infos in results:
            for column_info in column_infos:
                if column_info.id not in column_info_map:
                    column_info_map[column_info.id] = column_info

        retrieved_column_infos: list[ColumnInfo] = list(column_info_map.values())
        logger.info(f"检索到召回字段实体: {retrieved_column_infos}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_column_infos": retrieved_column_infos}
    except Exception as e:
        logger.warning(f"{step}: 降级为空结果 ({e})")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_column_infos": []}
