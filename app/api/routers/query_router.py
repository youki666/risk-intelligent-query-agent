from typing import Annotated

from fastapi import APIRouter, Depends, Request
from starlette.responses import StreamingResponse

from app.api.dependencies import (
    get_permission_service,
    get_query_service,
    get_session_service,
)
from app.api.schemas.query_schema import CreateSessionSchema, QuerySchema, SessionResponse
from app.security.middleware import extract_user_from_jwt
from app.services.permission_service import PermissionService
from app.services.query_service import QueryService
from app.services.session_service import SessionService

query_router = APIRouter()


@query_router.post("/api/query")
async def query_handler(
    query: QuerySchema,
    request: Request,
    query_service: Annotated[QueryService, Depends(get_query_service)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    user_info = await extract_user_from_jwt(request)

    permission_context = await permission_service.resolve_permission(
        user_info["user_id"], user_info["user_name"]
    )

    return StreamingResponse(
        query_service.query(
            query.query, permission_context,
            session_id=query.session_id, session_service=session_service,
        ),
        media_type="text/event-stream",
    )


@query_router.get("/api/sessions", response_model=list[SessionResponse])
async def list_sessions(
    request: Request,
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    user_info = await extract_user_from_jwt(request)
    return await session_service.get_sessions(user_info["user_id"])


@query_router.post("/api/sessions", response_model=SessionResponse)
async def create_session(
    body: CreateSessionSchema,
    request: Request,
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    user_info = await extract_user_from_jwt(request)
    session_id = await session_service.create_session(user_info["user_id"], body.title or "")
    sessions = await session_service.get_sessions(user_info["user_id"])
    for s in sessions:
        if s["session_id"] == session_id:
            return s
    return {"session_id": session_id, "title": "", "created_at": "", "updated_at": "", "message_count": 0}


@query_router.get("/api/sessions/{session_id}")
async def get_session(
    session_id: str,
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    messages = await session_service.get_history(session_id)
    return {"session_id": session_id, "messages": messages}


@query_router.delete("/api/sessions/{session_id}")
async def delete_session(
    session_id: str,
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    await session_service.delete_session(session_id)
    return {"status": "deleted", "session_id": session_id}




