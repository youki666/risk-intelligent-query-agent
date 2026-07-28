from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.prompt.prompt_loader import load_prompt
from app.security.permission_context import PermissionContext


SCENE_MAP = {
    "S1": "异常交易监控",
    "S2": "市场风险监控",
    "S3": "信用风险监控",
    "S4": "流动性风险监控",
    "S5": "合规监控",
    "S6": "操作风险监控",
    "S7": "审计稽核",
}


def _format_scene(scene_code: str) -> str:
    name = SCENE_MAP.get(scene_code, "")
    return f"{scene_code}({name})" if name else scene_code


async def scene_authorize(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """识别用户查询场景并校验权限"""
    writer = runtime.stream_writer
    step = "场景鉴权"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        permission_ctx: PermissionContext = runtime.context["permission_context"]
        query = state["query"]

        logger.info(permission_ctx)
        logger.info("permission_ctx==========")

        # LLM 识别场景
        prompt = PromptTemplate(
            template=load_prompt("scene_identify"),
            input_variables=["query"],
        )
        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser
        result = await chain.ainvoke({"query": query})

        scene_code = result.get("scene_code", "S1")
        entities = result.get("entities", [])

        logger.info(f"用户: {permission_ctx.user_id}, 角色: {permission_ctx.roles}")
        logger.info(f"识别场景: {scene_code}, 实体: {entities}")

        # 校验场景权限
        if permission_ctx.allowed_scenes and scene_code not in permission_ctx.allowed_scenes:
            allowed_desc = "、".join(_format_scene(s) for s in permission_ctx.allowed_scenes)
            raise PermissionError(
                f"您没有权限查询场景: {_format_scene(scene_code)}，允许的场景: {allowed_desc}"
            )

        # 校验实体权限：检查识别到的机构/营业部是否在用户数据范围内
        for entity in entities:
            entity_type = entity.get("type", "")
            entity_name = entity.get("name", "")
            entity_code = entity.get("code", "")

            # 如果是机构/营业部类型，校验 branch_id
            if entity_type in ("营业部", "机构", "分支机构", "ORG"):
                if permission_ctx.branch_ids:
                    entity_in_scope = (
                        entity_code in permission_ctx.branch_ids
                        or entity_name in permission_ctx.branch_ids
                    )
                    if entity_code and not entity_in_scope:
                        allowed_branches = "、".join(permission_ctx.branch_ids[:5])
                        if len(permission_ctx.branch_ids) > 5:
                            allowed_branches += f" 等{len(permission_ctx.branch_ids)}个"
                        raise PermissionError(
                            f"您没有权限查询 {entity_type}: {entity_name} ({entity_code})，"
                            f"允许的范围: {allowed_branches}"
                        )
                    if not entity_code and entity_name and not entity_in_scope:
                        raise PermissionError(
                            f"您没有权限查询 {entity_type}: {entity_name}"
                        )

            # 检查是否包含禁止的证券
            if entity_type in ("证券", "SECURITY") and entity_code:
                if entity_code in permission_ctx.excluded_securities:
                    raise PermissionError(f"您没有权限查询证券: {entity_name} ({entity_code})")

        # 附加权限信息到流输出
        writer({
            "type": "permission",
            "scene": scene_code,
            "user_roles": permission_ctx.roles,
            "branch_ids": permission_ctx.branch_ids,
            "message": f"场景鉴权通过: {scene_code}",
        })

        writer({"type": "progress", "step": step, "status": "success"})
        return {
            "scene_code": scene_code,
            "authorized_entities": entities,
            "row_filters": permission_ctx.row_filters,
        }
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
