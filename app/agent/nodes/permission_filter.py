from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState, TableInfoState
from app.core.log import logger
from app.security.permission_context import PermissionContext


async def permission_filter(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """基于权限裁剪字段和表结构上下文"""
    writer = runtime.stream_writer
    step = "权限过滤"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        permission_ctx: PermissionContext = runtime.context["permission_context"]
        table_infos: list[TableInfoState] = state.get("table_infos", [])

        # 构建禁止字段集合：所有被标记为不可见或需要脱敏的字段
        forbidden_columns: set[str] = set()
        for table_name, columns in permission_ctx.masked_columns.items():
            for col_name in columns:
                forbidden_columns.add(f"{table_name}.{col_name}")

        # 列级裁剪：去掉用户无权查看的字段
        filtered_table_infos = []
        for table_info in table_infos:
            visible_columns = [
                col for col in table_info["columns"]
                if f"{table_info['name']}.{col['name']}" not in forbidden_columns
            ]
            if visible_columns:
                filtered_table_infos.append({
                    **table_info,
                    "columns": visible_columns,
                })
        logger.info(f"权限过滤前{permission_ctx.row_filters}")
        # 注入行级 WHERE 条件提示
        row_filters = permission_ctx.row_filters
        if row_filters:
            writer({
                "type": "permission",
                "row_filters": row_filters,
                "message": "行级权限过滤条件已注入",
            })

        logger.info(f"权限过滤后保留 {len(filtered_table_infos)} 张表")
        writer({"type": "progress", "step": step, "status": "success"})
        return {
            "table_infos": filtered_table_infos,
            "row_filters": list(row_filters),
        }
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
