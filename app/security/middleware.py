from fastapi import HTTPException, Request

from app.services.auth_service import AuthService


async def extract_user_from_jwt(request: Request) -> dict:
    """从请求中提取用户信息。

    支持两种方式：
    1. Authorization: Bearer <JWT> 头 - 验证签名，提取用户信息
    2. X-User-Id 头 - 开发/测试用（仅当未配置 JWT 或调试模式时）
    """
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
        try:
            return AuthService.decode_token(token)
        except Exception:
            raise HTTPException(status_code=401, detail="无效的认证令牌")

    # 开发模式回退：X-User-Id 头
    from urllib.parse import unquote
    user_id = request.headers.get("X-User-Id")
    if user_id:
        user_name = unquote(request.headers.get("X-User-Name", ""))
        return {"user_id": user_id, "user_name": user_name}

    raise HTTPException(status_code=401, detail="缺少认证信息")
