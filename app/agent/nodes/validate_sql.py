import re

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.security.permission_context import PermissionContext
from app.security.sql_guard import SQLGuard


async def validate_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """校验 SQL 语法 + 权限合规检查 + SQL 安全检测"""
    writer = runtime.stream_writer
    step = "校验SQL"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        sql = state["sql"]
        dw_mysql_repository = runtime.context["dw_mysql_repository"]
        permission_ctx: PermissionContext = runtime.context["permission_context"]

        # SQL 安全检测：只读限制
        if not SQLGuard.is_read_only(sql):
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": "仅允许只读查询操作（SELECT/EXPLAIN/DESCRIBE/SHOW）"}

        # SQL 安全检测：黑名单关键字
        blacklisted = SQLGuard.contains_blacklisted_keywords(sql)
        if blacklisted:
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": f"SQL 包含禁止的关键词: {', '.join(blacklisted)}"}

        # SQL 安全检测：注入模式检测
        injections = SQLGuard.detect_injection_patterns(sql)
        if injections:
            logger.warning(f"检测到潜在 SQL 注入模式: {injections}")
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": "检测到潜在的 SQL 注入模式，查询被拒绝"}

        # 禁止 SELECT *
        if re.search(r"\bSELECT\s+\*\b", sql, re.IGNORECASE):
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": "不允许使用 SELECT *，请显式列出所需字段名"}

        # 语法校验
        try:
            await dw_mysql_repository.validate(sql)
        except Exception as e:
            logger.info(f"SQL语法错误：{str(e)}")
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": str(e)}

        # 权限合规校验：检查是否引用了禁止的字段
        compliance_error = _check_permission_compliance(sql, permission_ctx)
        if compliance_error:
            logger.info(f"SQL权限合规校验失败: {compliance_error}")
            writer({"type": "progress", "step": step, "status": "success"})
            return {"error": compliance_error}

        # 添加行数限制
        sql = SQLGuard.add_row_limit(sql)

        writer({"type": "progress", "step": step, "status": "success"})
        logger.info("SQL 安全检测、语法和权限校验通过")
        return {"error": None, "sql": sql}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise


def _check_permission_compliance(sql: str, permission_ctx: PermissionContext) -> str | None:
    """检查 SQL 是否引用了无权限的表/字段"""
    sql_lower = sql.lower()

    for table_name, columns in permission_ctx.masked_columns.items():
        table_lower = table_name.lower()
        for col_name in columns:
            col_lower = col_name.lower()
            if re.search(rf"\b{col_lower}\b", sql_lower):
                if re.search(rf"\b{table_lower}\b", sql_lower):
                    return f"SQL 引用了无权限字段: {table_name}.{col_name}"

    return None
