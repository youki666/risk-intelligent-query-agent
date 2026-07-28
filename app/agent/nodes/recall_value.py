import asyncio

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.value_info import ValueInfo
from app.prompt.prompt_loader import load_prompt


async def recall_value(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "召回字段取值"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        query = state["query"]
        keywords = state["keywords"]
        value_es_repository = runtime.context["value_es_repository"]
        cache_service = runtime.context.get("cache_service")

        # LLM 关键词扩展
        prompt = PromptTemplate(
            template=load_prompt("extend_keywords_for_value_recall"),
            input_variables=["query"],
        )
        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser

        if cache_service:
            result = await cache_service.get_or_set(
                cache_service._make_key("llm_val_kw", query),
                cache_service.METADATA_TTL,
                lambda: chain.ainvoke({"query": query}),
            )
        else:
            result = await chain.ainvoke({"query": query})
        keywords = list(set(keywords + result))

        # ES 并行检索所有关键词
        async def search_one(keyword):
            try:
                if cache_service:
                    return await cache_service.get_or_set(
                        cache_service._make_key("es_val", keyword),
                        cache_service.METADATA_TTL,
                        lambda: value_es_repository.search(keyword),
                        decoder=lambda data: [ValueInfo(**item) for item in data],
                    )
                else:
                    return await value_es_repository.search(keyword)
            except Exception:
                return []

        results = await asyncio.gather(*[search_one(kw) for kw in keywords])

        value_infos_map: dict[str, ValueInfo] = {}
        for result_list in results:
            for current_value_info in result_list:
                if current_value_info.id not in value_infos_map:
                    value_infos_map[current_value_info.id] = current_value_info

        retrieved_value_infos: list[ValueInfo] = list(value_infos_map.values())
        logger.info(f"检索到字段取值：{list(value_infos_map.keys())}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_value_infos": retrieved_value_infos}
    except Exception as e:
        logger.warning(f"{step}: 降级为空结果 ({e})")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_value_infos": []}
