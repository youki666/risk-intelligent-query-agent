from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.entities.column_info import ColumnInfo
from app.entities.column_metric import ColumnMetric
from app.entities.metric_info import MetricInfo
from app.entities.table_info import TableInfo
from app.models.column_info import ColumnInfoMySQL
from app.models.column_metric import ColumnMetricMySQL
from app.models.metric_info import MetricInfoMySQL
from app.models.table_info import TableInfoMySQL
from app.repositories.mysql.meta.mappers.column_info_mapper import ColumnInfoMapper
from app.repositories.mysql.meta.mappers.column_metric_mapper import ColumnMetricMapper
from app.repositories.mysql.meta.mappers.metric_info_mapper import MetricInfoMapper
from app.repositories.mysql.meta.mappers.table_info_mapper import TableInfoMapper


class MetaMySQLRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_all(self):
        """清空所有元数据表（按外键依赖顺序删除）"""
        await self.session.execute(text("DELETE FROM column_metric"))
        await self.session.execute(text("DELETE FROM metric_info"))
        await self.session.execute(text("DELETE FROM column_info"))
        await self.session.execute(text("DELETE FROM table_info"))
        await self.session.commit()

    async def save_table_infos(self, table_infos: list[TableInfo]):
        for table_info in table_infos:
            await self.session.merge(TableInfoMapper.to_model(table_info))

    async def save_column_infos(self, column_infos: list[ColumnInfo]):
        for column_info in column_infos:
            await self.session.merge(ColumnInfoMapper.to_model(column_info))

    async def save_metric_infos(self, metric_infos: list[MetricInfo]):
        for metric_info in metric_infos:
            await self.session.merge(MetricInfoMapper.to_model(metric_info))

    async def save_column_metrics(self, column_metrics: list[ColumnMetric]):
        for column_metric in column_metrics:
            await self.session.merge(ColumnMetricMapper.to_model(column_metric))

    async def get_column_info_by_id(self, id: str) -> ColumnInfo | None:
        column_info: ColumnInfoMySQL | None = await self.session.get(ColumnInfoMySQL, id)
        if column_info:
            return ColumnInfoMapper.to_entity(column_info)
        return None

    async def get_table_info_by_id(self, id: str) -> TableInfo | None:
        table_info: TableInfoMySQL | None = await self.session.get(TableInfoMySQL, id)
        if table_info:
            return TableInfoMapper.to_entity(table_info)
        return None

    async def get_key_columns_by_table_id(self, table_id: str) -> list[ColumnInfo]:
        sql = "select * from column_info where table_id = :table_id and role in ('primary_key','foreign_key')"
        result = await self.session.execute(text(sql), {"table_id": table_id})
        return [ColumnInfo(**dict(row)) for row in result.mappings().fetchall()]

    async def get_column_infos_by_ids(self, ids: list[str]) -> dict[str, ColumnInfo]:
        if not ids:
            return {}
        sql = "select * from column_info where id in :ids"
        result = await self.session.execute(text(sql), {"ids": tuple(ids)})
        return {str(row["id"]): ColumnInfo(**dict(row)) for row in result.mappings().fetchall()}

    async def get_table_infos_by_ids(self, ids: list[str]) -> dict[str, TableInfo]:
        if not ids:
            return {}
        sql = "select * from table_info where id in :ids"
        result = await self.session.execute(text(sql), {"ids": tuple(ids)})
        return {str(row["id"]): TableInfoMapper.to_entity(TableInfoMySQL(**dict(row))) for row in result.mappings().fetchall()}

    async def get_key_columns_by_table_ids(self, table_ids: list[str]) -> dict[str, list[ColumnInfo]]:
        if not table_ids:
            return {}
        sql = "select * from column_info where table_id in :table_ids and role in ('primary_key','foreign_key')"
        result = await self.session.execute(text(sql), {"table_ids": tuple(table_ids)})
        grouped: dict[str, list[ColumnInfo]] = {}
        for row in result.mappings().fetchall():
            table_id = str(row["table_id"])
            if table_id not in grouped:
                grouped[table_id] = []
            grouped[table_id].append(ColumnInfo(**dict(row)))
        return grouped
