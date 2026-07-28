import asyncio

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import (
    ColumnInfoState,
    DataAgentState,
    MetricInfoState,
    TableInfoState,
)
from app.core.log import logger
from app.entities.column_info import ColumnInfo
from app.entities.metric_info import MetricInfo
from app.entities.value_info import ValueInfo


async def merge_retrieved_info(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "合并召回信息"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        retrieved_column_infos: list[ColumnInfo] = state["retrieved_column_infos"]
        retrieved_metric_infos: list[MetricInfo] = state["retrieved_metric_infos"]
        retrieved_value_infos: list[ValueInfo] = state["retrieved_value_infos"]
        meta_mysql_repository = runtime.context["meta_mysql_repository"]

        retrieved_column_infos_map: dict[str, ColumnInfo] = {
            ci.id: ci for ci in retrieved_column_infos
        }

        # 收集需要补全的列 ID
        missing_column_ids = set()
        for retrieved_metric_info in retrieved_metric_infos:
            for relevant_column in retrieved_metric_info.relevant_columns:
                if relevant_column not in retrieved_column_infos_map:
                    missing_column_ids.add(relevant_column)

        for retrieved_value_info in retrieved_value_infos:
            column_id = retrieved_value_info.column_id
            if column_id not in retrieved_column_infos_map:
                missing_column_ids.add(column_id)

        # 批量补全缺失的列信息
        if missing_column_ids:
            fetched = await meta_mysql_repository.get_column_infos_by_ids(list(missing_column_ids))
            retrieved_column_infos_map.update(fetched)

        # 合并字段取值
        for retrieved_value_info in retrieved_value_infos:
            value = retrieved_value_info.value
            column_id = retrieved_value_info.column_id
            if column_id in retrieved_column_infos_map and value not in retrieved_column_infos_map[column_id].examples:
                retrieved_column_infos_map[column_id].examples.append(value)

        # 按表组织字段
        table_to_columns_map: dict[str, list[ColumnInfo]] = {}
        for column_info in retrieved_column_infos_map.values():
            table_id = column_info.table_id
            if table_id not in table_to_columns_map:
                table_to_columns_map[table_id] = []
            table_to_columns_map[table_id].append(column_info)

        # 批量补齐主外键 + 表信息
        table_ids = list(table_to_columns_map.keys())
        key_columns_map, table_infos_map = await asyncio.gather(
            meta_mysql_repository.get_key_columns_by_table_ids(table_ids),
            meta_mysql_repository.get_table_infos_by_ids(table_ids),
        )

        for table_id, key_columns in key_columns_map.items():
            existing_ids = {ci.id for ci in table_to_columns_map.get(table_id, [])}
            for key_column in key_columns:
                if key_column.id not in existing_ids:
                    table_to_columns_map[table_id].append(key_column)

        # 生成表上下文
        table_infos: list[TableInfoState] = []
        for table_id, column_infos in table_to_columns_map.items():
            table_info = table_infos_map.get(table_id)
            if table_info is None:
                continue
            columns = [
                ColumnInfoState(
                    name=ci.name, type=ci.type, role=ci.role,
                    examples=ci.examples, description=ci.description, alias=ci.alias,
                )
                for ci in column_infos
            ]
            table_infos.append(TableInfoState(
                name=table_info.name, role=table_info.role,
                description=table_info.description, columns=columns,
            ))

        metric_infos: list[MetricInfoState] = [
            MetricInfoState(
                name=mi.name, description=mi.description,
                relevant_columns=mi.relevant_columns, alias=mi.alias,
            )
            for mi in retrieved_metric_infos
        ]

        writer({"type": "progress", "step": step, "status": "success"})
        return {"table_infos": table_infos, "metric_infos": metric_infos}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
