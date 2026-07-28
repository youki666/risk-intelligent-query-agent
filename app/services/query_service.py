import json

from langchain_huggingface import HuggingFaceEndpointEmbeddings

from app.agent.context import DataAgentContext
from app.agent.graph import graph
from app.agent.nodes.explain_result import generate_explanation
from app.agent.state import DataAgentState
from app.core.log import logger
from app.repositories.es.entity_es_repository import EntityESRepository
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.entity_qdrant_repository import EntityQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.security.permission_context import PermissionContext
from app.services.cache_service import CacheService


class QueryService:
    def __init__(
        self,
        meta_mysql_repository: MetaMySQLRepository,
        embedding_client: HuggingFaceEndpointEmbeddings,
        dw_mysql_repository: DWMySQLRepository,
        column_qdrant_repository: ColumnQdrantRepository,
        metric_qdrant_repository: MetricQdrantRepository,
        value_es_repository: ValueESRepository,
        entity_es_repository: EntityESRepository,
        entity_qdrant_repository: EntityQdrantRepository,
        permission_repository: PermissionRepository,
    ):
        self.meta_mysql_repository = meta_mysql_repository
        self.dw_mysql_repository = dw_mysql_repository
        self.embedding_client = embedding_client
        self.column_qdrant_repository = column_qdrant_repository
        self.metric_qdrant_repository = metric_qdrant_repository
        self.value_es_repository = value_es_repository
        self.entity_es_repository = entity_es_repository
        self.entity_qdrant_repository = entity_qdrant_repository
        self.permission_repository = permission_repository
        self.cache_service = CacheService()

    async def query(self, query: str, permission_context: PermissionContext,
                    session_id: str = None, session_service=None):
        conversation_history = ""
        if session_id and session_service:
            conversation_history = await session_service.get_conversation_context(session_id)

        # 持久化用户消息
        if session_id and session_service:
            try:
                await session_service.add_message(session_id, "user", query)
            except Exception as e:
                logger.warning(f"用户消息持久化失败: {e}")

        state = DataAgentState(
            query=query,
            session_id=session_id or "",
            conversation_history=conversation_history,
        )
        context = DataAgentContext(
            column_qdrant_repository=self.column_qdrant_repository,
            embedding_client=self.embedding_client,
            metric_qdrant_repository=self.metric_qdrant_repository,
            value_es_repository=self.value_es_repository,
            meta_mysql_repository=self.meta_mysql_repository,
            dw_mysql_repository=self.dw_mysql_repository,
            entity_es_repository=self.entity_es_repository,
            entity_qdrant_repository=self.entity_qdrant_repository,
            permission_repository=self.permission_repository,
            permission_context=permission_context,
            cache_service=self.cache_service,
            session_id=session_id or "",
            session_service=session_service,
        )

        generated_sql = ""
        result_rows = 0
        error_message = ""
        final_state = None
        steps: list[dict] = []

        try:
            async for mode, chunk in graph.astream(
                input=state, context=context, stream_mode=["custom", "values"]
            ):
                if mode == "custom":
                    if chunk.get("type") == "progress":
                        # 收集步骤状态用于历史回放
                        step_name = chunk.get("step", "")
                        step_status = chunk.get("status", "")
                        steps = [s for s in steps if s.get("step") != step_name]
                        steps.append({"step": step_name, "status": step_status})
                    elif chunk.get("type") == "result":
                        generated_sql = chunk.get("sql", "")
                        result_rows = len(chunk.get("data", []))
                    elif chunk.get("type") == "error":
                        error_message = chunk.get("message", "")
                    yield f"data: {json.dumps(chunk, ensure_ascii=False, default=str)}\n\n"
                elif mode == "values":
                    final_state = chunk
        except Exception as e:
            error_message = str(e)
            error = {"type": "error", "message": str(e)}
            yield f"data: {json.dumps(error, ensure_ascii=False, default=str)}\n\n"

        # SQL 兜底：result 事件未触发时从 final_state 获取
        if not generated_sql and final_state:
            generated_sql = final_state.get("sql", "")

        # 主链路完成后，异步触发结果解释（不阻塞结果返回）
        explanation = None
        if final_state and final_state.get("result"):
            try:
                explanation = await generate_explanation(final_state)
                if explanation:
                    yield f"data: {json.dumps(explanation, ensure_ascii=False, default=str)}\n\n"
            except Exception:
                pass

        # 持久化助手消息
        # result_summary 只存前端渲染必需字段，sql 和 query 已单独存列，避免 JSON 过大
        # 长文本值截断，防止超出 result_summary 列容量
        result_sample = []
        if final_state and final_state.get("result"):
            for row in final_state["result"][:20]:
                trimmed = {}
                for k, v in row.items():
                    s = str(v) if v is not None else ""
                    trimmed[k] = s[:200] if len(s) > 200 else v
                result_sample.append(trimmed)

        persisted = {
            "rows": result_rows,
            "error": error_message,
            "result_sample": result_sample,
            "steps": steps,
            "explanation": explanation,
        }

        if error_message:
            display_content = f"查询失败：{error_message}"
        elif result_rows > 0:
            col_names = list(result_sample[0].keys()) if result_sample else []
            display_content = f"查询完成，共 {result_rows} 行。列：{', '.join(col_names[:10])}"
        else:
            display_content = "查询完成，结果为空。"

        if session_id and session_service:
            result_json = json.dumps(persisted, ensure_ascii=False, default=str)
            try:
                await session_service.add_message(
                    session_id, "assistant", display_content,
                    sql=generated_sql,
                    result_summary=result_json,
                )
                logger.info(
                    f"助手消息已持久化 session={session_id} "
                    f"rows={result_rows} sql_len={len(generated_sql)} summary_len={len(result_json)}"
                )
            except Exception as e:
                logger.error(f"助手消息持久化失败 session={session_id}: {e}")
        elif not session_id:
            logger.warning("缺少 session_id，跳过助手消息持久化")

        # 查询结束通知（最后一条 SSE 事件）
        done_event = {
            "type": "done",
            "rows": result_rows,
            "error": error_message,
            "sql": generated_sql,
            "content": display_content,
            "result_sample": result_sample,
            "steps": steps,
            "explanation": explanation,
        }
        yield f"data: {json.dumps(done_event, ensure_ascii=False, default=str)}\n\n"
