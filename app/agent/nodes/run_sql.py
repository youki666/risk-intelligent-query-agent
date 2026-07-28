import hashlib
import json
import re
import time
import uuid

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.prompt.prompt_loader import load_prompt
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

        # LLM 敏感字段识别 + 脱敏（在预配置脱敏之后，翻译之前）
        sensitive_map = await _llm_detect_sensitive_columns(masked_result, permission_ctx)
        masked_result = _apply_llm_masking(masked_result, sensitive_map)

        # 结果行级安全过滤
        masked_result = _filter_excluded_rows(masked_result, permission_ctx)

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

        logger.info(f"SQL执行结果：{len(result)} 行，脱敏后等待权限结果校验")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"error": None, "result": masked_result, "sql": sql}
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


async def _llm_detect_sensitive_columns(
    rows: list[dict], permission_ctx: PermissionContext
) -> dict[str, str]:
    """使用 LLM 识别 SQL 结果中需要脱敏的敏感字段，返回 {列名: mask_type}"""
    if not rows:
        return {}

    columns = list(rows[0].keys())
    result_sample = _format_result_sample(rows[:3], columns)

    already_masked = list({
        col
        for cols in permission_ctx.masked_columns.values()
        for col in cols
    })

    prompt = PromptTemplate(
        template=load_prompt("mask_sensitive_data"),
        input_variables=["result_sample", "masked_columns"],
    )

    try:
        chain = prompt | llm | JsonOutputParser()
        detection = await chain.ainvoke({
            "result_sample": result_sample,
            "masked_columns": ", ".join(already_masked) if already_masked else "无",
        })

        sensitive_map: dict[str, str] = {}
        for item in detection.get("sensitive_columns", []):
            col = item.get("column", "")
            mask_type = item.get("mask_type", "")
            if col in columns and mask_type in ("encrypt", "last4", "mask"):
                sensitive_map[col] = mask_type
                logger.info(f"LLM 识别敏感字段: {col} → {mask_type} ({item.get('reason', '')})")

        return sensitive_map
    except Exception as e:
        logger.warning(f"LLM 敏感字段识别失败: {e}")
        return {}


def _format_result_sample(rows: list[dict], columns: list[str]) -> str:
    """将查询结果前几行格式化为易读的表格文本"""
    lines = ["## 列名", ", ".join(columns), "", "## 示例数据"]
    for i, row in enumerate(rows):
        lines.append(f"--- 行 {i + 1} ---")
        for col in columns:
            val = str(row.get(col, ""))
            lines.append(f"  {col}: {val}")
    return "\n".join(lines)


def _apply_llm_masking(rows: list[dict], sensitive_map: dict[str, str]) -> list[dict]:
    """根据 LLM 识别的敏感字段映射，对结果数据执行脱敏"""
    if not sensitive_map:
        return rows

    for row in rows:
        for col, mask_type in sensitive_map.items():
            if col not in row or row[col] is None:
                continue
            value = str(row[col])
            if mask_type == "encrypt":
                row[col] = _mask_encrypt(value)
            elif mask_type == "last4":
                row[col] = _mask_last4(value)
            elif mask_type == "mask":
                row[col] = _mask_partial(value)
    return rows


def _mask_encrypt(value: str) -> str:
    """加密脱敏：SHA256 后取前 8 位 + ***"""
    if not value:
        return MASK_CHAR
    h = hashlib.sha256(value.encode()).hexdigest()[:8]
    return f"{h}***"


def _mask_last4(value: str) -> str:
    """手机号脱敏：只保留后 4 位"""
    if len(value) <= 4:
        return value
    return MASK_CHAR + value[-4:]


def _mask_partial(value: str) -> str:
    """部分脱敏：保留首尾字符"""
    if len(value) <= 2:
        return value
    return value[0] + MASK_CHAR + value[-1]


def _filter_excluded_rows(rows: list[dict], permission_ctx: PermissionContext) -> list[dict]:
    """过滤排除的证券代码对应的行"""
    if not permission_ctx.excluded_securities:
        return rows
    excluded = set(permission_ctx.excluded_securities)
    return [row for row in rows if str(row.get("security_id", "")) not in excluded]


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
