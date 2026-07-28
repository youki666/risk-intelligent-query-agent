import yaml

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate

from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.prompt.prompt_loader import load_prompt


async def generate_explanation(state: DataAgentState) -> dict:
    """Generate natural-language explanation of the SQL and results.

    Called outside the main LangGraph pipeline so it doesn't block result delivery.
    Returns the explanation dict or None on failure.
    """
    try:
        result = state.get("result", [])
        if not result:
            return {}

        result_sample = result[:5]
        row_count = len(result)
        columns = list(result[0].keys()) if result else []

        prompt = PromptTemplate(
            template=load_prompt("explain_result"),
            input_variables=[
                "query", "sql", "table_infos", "metric_infos",
                "result_sample", "row_count", "columns",
            ],
        )
        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser

        explanation = await chain.ainvoke({
            "query": state["query"],
            "sql": state.get("sql", ""),
            "table_infos": yaml.dump(state.get("table_infos", []), allow_unicode=True),
            "metric_infos": yaml.dump(state.get("metric_infos", []), allow_unicode=True),
            "result_sample": yaml.dump(result_sample, allow_unicode=True),
            "row_count": row_count,
            "columns": ", ".join(columns),
        })

        return {
            "type": "explanation",
            "sql_explanation": explanation.get("sql_explanation", ""),
            "metric_explanation": explanation.get("metric_explanation", ""),
            "result_explanation": explanation.get("result_explanation", ""),
        }
    except Exception as e:
        logger.error(f"generate_explanation failed: {e}")
        return None
