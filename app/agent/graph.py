"""
券商智能风控取数系统 Agent 图编排

基于 LangGraph 多节点编排，包含场景鉴权、权限裁剪、实体匹配等风控特化节点。
整体流程（14 节点）：
  抽取关键词 -> 场景鉴权 -> 并行召回(字段/取值/指标/实体)
  -> 合并召回 -> 权限过滤 -> 并行过滤(表/指标) -> 补充上下文
  -> 生成SQL -> 校验SQL -> [校验失败→LLM纠错(最多3次)] -> 执行SQL -> 权限结果校验
结果解释由 query_service 在链路完成后异步触发，不阻塞主流程。
"""


from langgraph.constants import END, START
from langgraph.graph import StateGraph

from app.agent.context import DataAgentContext
from app.agent.nodes.add_extra_context import add_extra_context
from app.agent.nodes.correct_sql import correct_sql
from app.agent.nodes.enforce_permission_result import enforce_permission_result
from app.agent.nodes.extract_keywords import extract_keywords
from app.agent.nodes.filter_metric import filter_metric
from app.agent.nodes.filter_table import filter_table
from app.agent.nodes.generate_sql import generate_sql
from app.agent.nodes.merge_retrieved_info import merge_retrieved_info
from app.agent.nodes.permission_filter import permission_filter
from app.agent.nodes.recall_column import recall_column
from app.agent.nodes.recall_entity import recall_entity
from app.agent.nodes.recall_metric import recall_metric
from app.agent.nodes.recall_value import recall_value
from app.agent.nodes.run_sql import run_sql
from app.agent.nodes.scene_authorize import scene_authorize
from app.agent.nodes.validate_sql import validate_sql
from app.agent.state import DataAgentState

graph_builder = StateGraph(state_schema=DataAgentState, context_schema=DataAgentContext)

# 注册节点
graph_builder.add_node("extract_keywords", extract_keywords)
graph_builder.add_node("scene_authorize", scene_authorize)
graph_builder.add_node("recall_column", recall_column)
graph_builder.add_node("recall_value", recall_value)
graph_builder.add_node("recall_metric", recall_metric)
graph_builder.add_node("recall_entity", recall_entity)
graph_builder.add_node("merge_retrieved_info", merge_retrieved_info)
graph_builder.add_node("permission_filter", permission_filter)
graph_builder.add_node("filter_table", filter_table)
graph_builder.add_node("filter_metric", filter_metric)
graph_builder.add_node("add_extra_context", add_extra_context)
graph_builder.add_node("generate_sql", generate_sql)
graph_builder.add_node("validate_sql", validate_sql)
graph_builder.add_node("correct_sql", correct_sql)
graph_builder.add_node("run_sql", run_sql)
graph_builder.add_node("enforce_permission_result", enforce_permission_result)
# explain_result 已移出主链路，由 query_service 异步触发，避免阻塞结果返回

# 边定义
graph_builder.add_edge(START, "extract_keywords")
graph_builder.add_edge("extract_keywords", "scene_authorize")

# 场景鉴权通过后，并行进入四路召回
graph_builder.add_edge("scene_authorize", "recall_column")
graph_builder.add_edge("scene_authorize", "recall_value")
graph_builder.add_edge("scene_authorize", "recall_metric")
graph_builder.add_edge("scene_authorize", "recall_entity")

# 四路召回汇入合并节点
graph_builder.add_edge("recall_column", "merge_retrieved_info")
graph_builder.add_edge("recall_value", "merge_retrieved_info")
graph_builder.add_edge("recall_metric", "merge_retrieved_info")
graph_builder.add_edge("recall_entity", "merge_retrieved_info")

# 合并后进入权限过滤
graph_builder.add_edge("merge_retrieved_info", "permission_filter")

# 权限过滤后并行进入表过滤和指标过滤
graph_builder.add_edge("permission_filter", "filter_table")
graph_builder.add_edge("permission_filter", "filter_metric")

# 过滤完成后汇入上下文补充
graph_builder.add_edge("filter_table", "add_extra_context")
graph_builder.add_edge("filter_metric", "add_extra_context")

# SQL 生成与校验
graph_builder.add_edge("add_extra_context", "generate_sql")
graph_builder.add_edge("generate_sql", "validate_sql")

# 校验分支：通过则执行，失败则先修正再执行
graph_builder.add_conditional_edges(
    source="validate_sql",
    path=lambda state: "run_sql" if state["error"] is None else "correct_sql",
    path_map={"run_sql": "run_sql", "correct_sql": "correct_sql"},
)
graph_builder.add_edge("correct_sql", "run_sql")
graph_builder.add_conditional_edges(
    source="run_sql",
    path=lambda state: (
        "correct_sql"
        if state.get("error") and state.get("run_sql_retries", 0) < 3
        else "enforce_permission_result"
    ),
    path_map={"correct_sql": "correct_sql", "enforce_permission_result": "enforce_permission_result"},
)
graph_builder.add_edge("enforce_permission_result", END)

graph = graph_builder.compile()
