import asyncio

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.metric_info import MetricInfo
from app.prompt.prompt_loader import load_prompt


async def recall_metric(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "召回指标信息"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        query = state["query"]
        keywords = state["keywords"]
        embedding_client = runtime.context["embedding_client"]
        metric_qdrant_repository = runtime.context["metric_qdrant_repository"]
        cache_service = runtime.context.get("cache_service")

        # LLM 关键词扩展
        prompt = PromptTemplate(
            template=load_prompt("extend_keywords_for_metric_recall"),
            input_variables=["query"],
        )
        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser

        if cache_service:
            result = await cache_service.get_or_set(
                cache_service._make_key("llm_met_kw", query),
                cache_service.METADATA_TTL,
                lambda: chain.ainvoke({"query": query}),
            )
        else:
            result = await chain.ainvoke({"query": query})
        keywords = list(set(keywords + result))

        # 批量 embedding + 并行检索
        embeddings = await embedding_client.aembed_documents(keywords)

        async def search_one(embedding, keyword):
            try:
                if cache_service:
                    return await cache_service.get_or_set(
                        cache_service._make_key("met_search", keyword),
                        cache_service.METADATA_TTL,
                        lambda: metric_qdrant_repository.search(embedding),
                        decoder=lambda data: [MetricInfo(**item) for item in data],
                    )
                else:
                    return await metric_qdrant_repository.search(embedding)
            except Exception:
                return []

        results = await asyncio.gather(
            *[search_one(emb, kw) for emb, kw in zip(embeddings, keywords)]
        )

        metric_info_map: dict[str, MetricInfo] = {}
        for metric_infos in results:
            for metric_info in metric_infos:
                if metric_info.id not in metric_info_map:
                    metric_info_map[metric_info.id] = metric_info

        retrieved_metric_infos: list[MetricInfo] = list(metric_info_map.values())
        logger.info(f"检索到指标信息：{list(metric_info_map.keys())}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_metric_infos": retrieved_metric_infos}
    except Exception as e:
        logger.warning(f"{step}: 降级为空结果 ({e})")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_metric_infos": []}
