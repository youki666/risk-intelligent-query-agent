import json
import re
import time
import uuid

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.security.permission_context import PermissionContext


MASK_CHAR = "****"


async def run_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """执行 SQL，结果脱敏，并写入审计日志"""
    writer = runtime.stream_writer
    step = "执行SQL"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        sql = _strip_markdown_fences(state["sql"])
        dw_mysql_repository = runtime.context["dw_mysql_repository"]
        permission_ctx: PermissionContext = runtime.context["permission_context"]
        permission_repository = runtime.context["permission_repository"]

        start_time = time.time()

        # 执行 SQL
        result = await dw_mysql_repository.run(sql)
        execution_time = int((time.time() - start_time) * 1000)

        # 结果脱敏（必须在翻译之前，因为 masked_columns 用的是英文字段名）
        masked_result = _apply_masking(result, permission_ctx)

        # 列名翻译（英文 → 中文）
        col_name_map = _build_column_name_map(state.get("table_infos", []))
        masked_result = _translate_column_names(masked_result, col_name_map)

        # 写入审计日志
        await _write_audit_log(
            permission_repository=permission_repository,
            permission_ctx=permission_ctx,
            query_text=state["query"],
            scene_code=state.get("scene_code", ""),
            generated_sql=sql,
            execution_time=execution_time,
            result_rows=len(result),
        )

        logger.info(f"SQL执行结果：{len(result)} 行")
        writer({"type": "progress", "step": step, "status": "success"})
        writer({"type": "result", "data": masked_result})
        return {"error": None}
    except Exception as e:
        retries = state.get("run_sql_retries", 0) + 1
        logger.error(f"{step} failed (retry {retries}/3): {e}")
        writer({"type": "progress", "step": step, "status": "error"})

        if retries >= 3:
            writer({"type": "error", "message": f"SQL 执行失败（已重试 {retries} 次）: {e}"})

        return {"error": str(e), "run_sql_retries": retries}


def _apply_masking(rows: list[dict], permission_ctx: PermissionContext) -> list[dict]:
    """对敏感字段值进行脱敏处理"""
    if not permission_ctx.masked_columns:
        return rows

    for row in rows:
        for table_name, columns in permission_ctx.masked_columns.items():
            for col_name in columns:
                if col_name in row:
                    row[col_name] = MASK_CHAR
    return rows


def _strip_markdown_fences(text: str) -> str:
    """移除 LLM 返回 SQL 时包裹的 markdown 代码块标记"""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _build_column_name_map(table_infos: list[dict]) -> dict[str, str]:
    """从 table_infos 构建英文字段名 → 中文描述的映射"""
    name_map: dict[str, str] = {}
    for table in table_infos:
        for col in table.get("columns", []):
            eng = col.get("name", "")
            cn = col.get("description", "") or col.get("alias", [None])[0] or eng
            name_map[eng] = cn
    return name_map


def _translate_column_names(rows: list[dict], name_map: dict[str, str]) -> list[dict]:
    """将查询结果中的英文字段名替换为中文描述"""
    if not name_map:
        return rows
    return [
        {name_map.get(key, key): value for key, value in row.items()}
        for row in rows
    ]


async def _write_audit_log(
    permission_repository,
    permission_ctx: PermissionContext,
    query_text: str,
    scene_code: str,
    generated_sql: str,
    execution_time: int,
    result_rows: int,
):
    try:
        await permission_repository.insert_audit_log({
            "audit_id": str(uuid.uuid4()),
            "user_id": permission_ctx.user_id,
            "role_id": ",".join(permission_ctx.roles),
            "query_text": query_text,
            "scene_code": scene_code,
            "generated_sql": generated_sql,
            "permission_ctx": json.dumps(permission_ctx.to_dict(), ensure_ascii=False),
            "execution_time": execution_time,
            "result_rows": result_rows,
            "is_abnormal": 1 if result_rows > 10000 else 0,
        })
    except Exception as e:
        logger.warning(f"审计日志写入失败: {e}")
