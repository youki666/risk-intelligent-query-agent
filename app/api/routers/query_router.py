from typing import Annotated

from fastapi import APIRouter, Depends, Request
from starlette.responses import StreamingResponse

from app.api.dependencies import get_permission_service, get_query_service
from app.api.schemas.query_schema import QuerySchema
from app.security.middleware import extract_user_from_jwt
from app.services.permission_service import PermissionService
from app.services.query_service import QueryService

query_router = APIRouter()


@query_router.post("/api/query")
async def query_handler(
    query: QuerySchema,
    request: Request,
    query_service: Annotated[QueryService, Depends(get_query_service)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service)],
):
    user_info = await extract_user_from_jwt(request)

    permission_context = await permission_service.resolve_permission(
        user_info["user_id"], user_info["user_name"]
    )

    return StreamingResponse(
        query_service.query(query.query, permission_context),
        media_type="text/event-stream",
    )
