from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_auth_service
from app.api.schemas.auth_schema import LoginRequest, TokenResponse
from app.services.auth_service import AuthService

auth_router = APIRouter(prefix="/api/auth", tags=["认证路由"])


@auth_router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    user = await auth_service.authenticate(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token, expires_in = auth_service.create_access_token(
        user["user_id"], user["display_name"]
    )
    return TokenResponse(
        access_token=token,
        user_id=user["user_id"],
        display_name=user["display_name"],
        expires_in=expires_in,
    )
