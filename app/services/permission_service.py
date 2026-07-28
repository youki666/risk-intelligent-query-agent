from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.security.permission_context import PermissionContext
from app.security.permission_resolver import PermissionResolver


class PermissionService:
    def __init__(self, permission_repository: PermissionRepository):
        self.resolver = PermissionResolver(permission_repository)

    async def resolve_permission(self, user_id: str, user_name: str = "") -> PermissionContext:
        return await self.resolver.resolve(user_id, user_name)
