from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.conf.app_config import app_config
from app.security.sql_guard import SQLGuard


class DWMySQLRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def validate(self, sql: str):
        sql = f"explain {sql}"
        await self.session.execute(text(sql))

    async def run(self, sql: str) -> list[dict]:
        timeout = app_config.security.sql.statement_timeout_ms
        await self.session.execute(text(f"SET SESSION max_execution_time = {timeout}"))
        limited_sql = SQLGuard.add_row_limit(sql)
        result = await self.session.execute(text(limited_sql))
        return [dict(row) for row in result.mappings().fetchall()]

    async def get_db_info(self):
        result = await self.session.execute(text("select version()"))
        version = result.scalar()
        dialect = self.session.bind.dialect.name
        return {"dialect": dialect, "version": version}

    async def get_column_types(self, table_name: str) -> dict[str, str]:
        result = await self.session.execute(text(f"show columns from {table_name}"))
        return {row.Field: row.Type for row in result.fetchall()}

    async def get_column_values(self, table_name: str, column_name: str, limit: int):
        sql = f"select distinct {column_name} from {table_name} limit {limit}"
        result = await self.session.execute(text(sql))
        return result.scalars().fetchall()
