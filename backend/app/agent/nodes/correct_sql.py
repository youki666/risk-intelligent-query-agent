import re
import yaml
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.prompt.prompt_loader import load_prompt


async def correct_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "校正SQL"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        prompt = PromptTemplate(
            template=load_prompt("correct_sql"),
            input_variables=[
                "table_infos", "metric_infos", "date_info", "db_info",
                "query", "sql", "error",
            ],
        )
        output_parser = StrOutputParser()
        chain = prompt | llm | output_parser

        result = await chain.ainvoke({
            "table_infos": yaml.dump(state["table_infos"], allow_unicode=True, sort_keys=False),
            "metric_infos": yaml.dump(state["metric_infos"], allow_unicode=True, sort_keys=False),
            "date_info": yaml.dump(state["date_info"], allow_unicode=True, sort_keys=False),
            "db_info": yaml.dump(state["db_info"], allow_unicode=True, sort_keys=False),
            "query": state["query"],
            "sql": state["sql"],
            "error": state["error"],
        })

        sql = _extract_sql(result)
        logger.info(f"校正后的SQL：{sql}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"sql": sql, "error": None}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise


def _extract_sql(text: str) -> str:
    """从 LLM 输出中提取纯 SQL，移除 markdown 代码块和解释文字"""
    text = text.strip()
    # 优先提取 markdown 代码块中的 SQL
    m = re.search(r"```(?:sql)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if m:
        return m.group(1).strip()
    # 去掉首尾的 markdown 围栏
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()
