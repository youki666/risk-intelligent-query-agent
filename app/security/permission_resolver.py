from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.security.permission_context import PermissionContext


class PermissionResolver:
    """权限解析服务：根据用户 ID 查询权限表，拼装 PermissionContext"""

    def __init__(self, permission_repository: PermissionRepository):
        self.permission_repository = permission_repository

    async def resolve(self, user_id: str, user_name: str = "") -> PermissionContext:
        roles = await self.permission_repository.get_user_roles(user_id)
        role_ids = [r["role_id"] for r in roles]
        role_names = [r["role_name"] for r in roles]

        data_scopes = await self.permission_repository.get_data_scopes(role_ids)
        scene_perms = await self.permission_repository.get_scene_permissions(role_ids)
        col_perms = await self.permission_repository.get_column_permissions(role_ids)

        branch_ids = [s["scope_value"] for s in data_scopes if s["scope_type"] == "机构" and s["is_exclude"] == 0]
        account_groups = [s["scope_value"] for s in data_scopes if s["scope_type"] == "账户组" and s["is_exclude"] == 0]
        excluded_securities = [s["scope_value"] for s in data_scopes if s["scope_type"] == "证券" and s["is_exclude"] == 1]

        allowed_scenes = [s["scene_code"] for s in scene_perms if s["is_allowed"] == 1]
        max_date_range = min((s["max_date_range"] for s in scene_perms), default=365)

        masked_columns: dict[str, list[str]] = {}
        for cp in col_perms:
            if cp["is_masked"] == 1:
                table = cp["table_name"]
                if table not in masked_columns:
                    masked_columns[table] = []
                masked_columns[table].append(cp["column_name"])

        return PermissionContext(
            user_id=user_id,
            user_name=user_name,
            roles=role_names,
            branch_ids=branch_ids,
            account_groups=account_groups,
            excluded_securities=excluded_securities,
            allowed_scenes=allowed_scenes,
            max_date_range_days=max_date_range,
            masked_columns=masked_columns,
        )
