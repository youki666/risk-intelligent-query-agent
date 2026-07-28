from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.security.permission_context import PermissionContext


async def enforce_permission_result(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """Post-execution node: validate row-level filters were applied and filter excluded data."""
    writer = runtime.stream_writer
    step = "权限结果校验"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        permission_ctx: PermissionContext = runtime.context["permission_context"]
        result = state.get("result")

        if not result:
            writer({"type": "progress", "step": step, "status": "success"})
            return {}

        filtered = _filter_excluded_rows(result, permission_ctx)
        filtered = _validate_date_range(filtered, permission_ctx)

        if len(filtered) != len(result):
            logger.info(f"权限结果过滤: {len(result)} -> {len(filtered)} 行")

        writer({"type": "progress", "step": step, "status": "success"})

        # 最终结果事件：权限校验完成后才发送给前端
        generated_sql = state.get("sql", "")
        writer({"type": "result", "data": filtered, "sql": generated_sql})

        return {"result": filtered}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        return {}


def _filter_excluded_rows(rows: list[dict], permission_ctx: PermissionContext) -> list[dict]:
    """Remove rows referencing excluded securities."""
    if not permission_ctx.excluded_securities:
        return rows
    excluded = set(permission_ctx.excluded_securities)
    filtered = []
    for row in rows:
        security_id = str(row.get("security_id") or row.get("证券代码") or "")
        if security_id in excluded:
            continue
        filtered.append(row)
    return filtered


def _validate_date_range(rows: list[dict], permission_ctx: PermissionContext) -> list[dict]:
    """Log warning if result may exceed max date range (non-blocking)."""
    if not permission_ctx.max_date_range_days:
        return rows
    if len(rows) > 10000:
        logger.warning(f"Result set large ({len(rows)} rows), verify date range compliance")
    return rows
