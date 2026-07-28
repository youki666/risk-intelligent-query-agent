import time

from app.agent.context import DataAgentContext
from app.agent.graph import graph
from app.agent.state import DataAgentState
from app.core.log import logger
from app.evaluation.models import EvalQuestion, EvalResult
from app.evaluation.recall_evaluator import RecallEvaluator
from app.evaluation.sql_evaluator import SQLEvaluator
from app.services.cache_service import CacheService


class EvalRunner:
    """Run a question through the full LangGraph pipeline and score the result."""

    def __init__(
        self,
        embedding_client,
        column_qdrant_repository,
        metric_qdrant_repository,
        value_es_repository,
        entity_es_repository,
        entity_qdrant_repository,
        meta_mysql_repository,
        dw_mysql_repository,
        permission_repository,
        permission_context,
    ):
        self.embedding_client = embedding_client
        self.column_qdrant_repository = column_qdrant_repository
        self.metric_qdrant_repository = metric_qdrant_repository
        self.value_es_repository = value_es_repository
        self.entity_es_repository = entity_es_repository
        self.entity_qdrant_repository = entity_qdrant_repository
        self.meta_mysql_repository = meta_mysql_repository
        self.dw_mysql_repository = dw_mysql_repository
        self.permission_repository = permission_repository
        self.permission_context = permission_context

    async def run_single(self, question: EvalQuestion) -> EvalResult:
        result = EvalResult(
            question_id=question.id,
            query=question.query,
            expected_sql=question.expected_sql,
            expected_row_count=question.expected_result_count,
        )

        start = time.time()

        try:
            state = DataAgentState(
                query=question.query,
                session_id="",
                conversation_history="",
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
                permission_context=self.permission_context,
                cache_service=CacheService(),
                session_id="",
                session_service=None,
            )

            final_state = None
            async for mode, chunk in graph.astream(
                input=state, context=context, stream_mode=["custom", "values"]
            ):
                if mode == "values":
                    final_state = chunk

            if final_state is None:
                result.execution_error = "Graph returned no final state"
                result.passed = False
                result.latency_ms = int((time.time() - start) * 1000)
                return result

            # --- Populate result ---
            generated_sql = final_state.get("sql", "")
            result.generated_sql = generated_sql

            error = final_state.get("error")
            result.execution_success = error is None
            if error:
                result.execution_error = str(error)

            result_data = final_state.get("result", [])
            result.result_row_count = len(result_data) if result_data else 0

            # --- SQL evaluation ---
            if question.expected_sql and generated_sql:
                result.sql_exact_match = SQLEvaluator.exact_match(
                    generated_sql, question.expected_sql
                )

            # --- Recall evaluation (tables) ---
            table_infos = final_state.get("table_infos", [])
            retrieved_tables = RecallEvaluator.extract_table_names(table_infos)
            result.retrieved_tables = retrieved_tables

            if question.expected_tables:
                result.recall_precision = RecallEvaluator.compute_precision(
                    retrieved_tables, question.expected_tables
                )
                result.recall_recall = RecallEvaluator.compute_recall(
                    retrieved_tables, question.expected_tables
                )
            else:
                result.recall_precision = 1.0
                result.recall_recall = 1.0

            # --- Metric recall ---
            if question.expected_metrics:
                metric_infos = final_state.get("metric_infos", [])
                retrieved_metrics = RecallEvaluator.extract_metric_names(metric_infos)
                result.metric_recall = RecallEvaluator.compute_recall(
                    retrieved_metrics, question.expected_metrics
                )
            else:
                result.metric_recall = 1.0

            # --- Row count check ---
            row_count_ok = True
            if question.expected_result_count:
                lo, hi = question.expected_result_count
                row_count_ok = lo <= result.result_row_count <= hi

            # --- Overall verdict ---
            sql_ok = not question.expected_sql or result.sql_exact_match
            recall_ok = result.recall_recall >= 0.5 and result.metric_recall >= 0.5

            result.passed = (
                result.execution_success and sql_ok and row_count_ok and recall_ok
            )

        except Exception as e:
            logger.error(f"Eval {question.id} failed: {e}")
            result.execution_error = str(e)
            result.passed = False

        result.latency_ms = int((time.time() - start) * 1000)
        return result
