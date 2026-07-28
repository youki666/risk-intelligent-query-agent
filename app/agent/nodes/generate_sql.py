import yaml
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.prompt.prompt_loader import load_prompt
from app.security.permission_context import PermissionContext


async def generate_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """基于已检索和过滤的上下文生成 SQL，并嵌入权限约束"""
    writer = runtime.stream_writer
    step = "生成SQL"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        table_infos = state["table_infos"]
        metric_infos = state["metric_infos"]
        date_info = state["date_info"]
        db_info = state["db_info"]
        query = state["query"]
        row_filters = state.get("row_filters", [])
        conversation_history = state.get("conversation_history", "")

        permission_ctx: PermissionContext = runtime.context["permission_context"]
        max_date_range = permission_ctx.max_date_range_days

        # 构建权限约束提示
        permission_constraints = _build_permission_constraints(row_filters, permission_ctx)

        prompt = PromptTemplate(
            template=load_prompt("generate_sql"),
            input_variables=[
                "table_infos", "metric_infos", "date_info", "db_info",
                "query", "permission_constraints", "max_date_range",
                "conversation_history",
            ],
        )
        output_parser = StrOutputParser()
        chain = prompt | llm | output_parser

        result = await chain.ainvoke({
            "table_infos": yaml.dump(table_infos, allow_unicode=True, sort_keys=False),
            "metric_infos": yaml.dump(metric_infos, allow_unicode=True, sort_keys=False),
            "date_info": yaml.dump(date_info, allow_unicode=True, sort_keys=False),
            "db_info": yaml.dump(db_info, allow_unicode=True, sort_keys=False),
            "query": query,
            "permission_constraints": permission_constraints,
            "max_date_range": max_date_range,
            "conversation_history": conversation_history or "（无历史对话）",
        })

        logger.info(f"生成的SQL：{result}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"sql": result}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise


def _build_permission_constraints(row_filters: list[str], permission_ctx: PermissionContext) -> str:
    lines = ["## 权限约束（必须严格遵守）", ""]

    if row_filters:
        lines.append("以下 WHERE 条件必须包含在 SQL 中，不可省略：")
        for f in row_filters:
            lines.append(f"  AND {f}")
        lines.append("")

    if permission_ctx.masked_columns:
        lines.append("以下字段不可出现在 SQL 的任何位置（SELECT/WHERE/GROUP BY 等）：")
        for table, cols in permission_ctx.masked_columns.items():
            for col in cols:
                lines.append(f"  - {table}.{col}")
        lines.append("")

    lines.append(f"查询时间范围限制：最多查询 {permission_ctx.max_date_range_days} 天内的数据。")
    return "\n".join(lines)
