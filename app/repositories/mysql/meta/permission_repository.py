from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PermissionRepository:
    """权限配置表查询仓储"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_user_roles(self, user_id: str) -> list[dict]:
        """查询用户的所有角色"""
        sql = """
            SELECT r.role_id, r.role_name, r.role_level
            FROM sys_role r
            JOIN sys_user_role ur ON r.role_id = ur.role_id
            WHERE ur.user_id = :user_id
        """
        result = await self.session.execute(text(sql), {"user_id": user_id})
        return [dict(row) for row in result.mappings().fetchall()]

    async def get_data_scopes(self, role_ids: list[str]) -> list[dict]:
        """查询角色对应的数据范围权限"""
        if not role_ids:
            return []
        placeholders = ",".join([f":role_{i}" for i in range(len(role_ids))])
        params = {f"role_{i}": rid for i, rid in enumerate(role_ids)}
        sql = f"""
            SELECT role_id, scope_type, scope_value, scope_operator, is_exclude
            FROM sys_data_scope
            WHERE role_id IN ({placeholders})
        """
        result = await self.session.execute(text(sql), params)
        return [dict(row) for row in result.mappings().fetchall()]

    async def get_scene_permissions(self, role_ids: list[str]) -> list[dict]:
        """查询角色的场景权限"""
        if not role_ids:
            return []
        placeholders = ",".join([f":role_{i}" for i in range(len(role_ids))])
        params = {f"role_{i}": rid for i, rid in enumerate(role_ids)}
        sql = f"""
            SELECT role_id, scene_code, is_allowed, max_date_range
            FROM sys_scene_permission
            WHERE role_id IN ({placeholders})
        """
        result = await self.session.execute(text(sql), params)
        return [dict(row) for row in result.mappings().fetchall()]

    async def get_column_permissions(self, role_ids: list[str]) -> list[dict]:
        """查询角色的字段权限"""
        if not role_ids:
            return []
        placeholders = ",".join([f":role_{i}" for i in range(len(role_ids))])
        params = {f"role_{i}": rid for i, rid in enumerate(role_ids)}
        sql = f"""
            SELECT role_id, table_name, column_name, is_visible, is_masked, mask_rule
            FROM sys_column_permission
            WHERE role_id IN ({placeholders})
        """
        result = await self.session.execute(text(sql), params)
        return [dict(row) for row in result.mappings().fetchall()]

    async def insert_audit_log(self, audit_data: dict):
        """写入操作审计日志"""
        sql = """
            INSERT INTO sys_query_audit
                (audit_id, user_id, role_id, query_text, scene_code, generated_sql,
                 permission_ctx, execution_time, result_rows, is_abnormal, query_time)
            VALUES
                (:audit_id, :user_id, :role_id, :query_text, :scene_code, :generated_sql,
                 :permission_ctx, :execution_time, :result_rows, :is_abnormal, NOW())
        """
        await self.session.execute(text(sql), audit_data)
        await self.session.commit()
