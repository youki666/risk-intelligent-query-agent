from urllib.parse import unquote

from fastapi import Request, HTTPException


async def extract_user_from_jwt(request: Request) -> dict:
    """从请求中提取用户信息。

    生产环境应从 JWT token 中解析，当前支持两种方式：
    1. Authorization: Bearer <JWT> 头
    2. X-User-Id 头（开发/测试用）
    """
    user_id = request.headers.get("X-User-Id")
    user_name = unquote(request.headers.get("X-User-Name", ""))

    if not user_id:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                from jose import jwt
                payload = jwt.decode(token, None, options={"verify_signature": False})
                user_id = payload.get("sub") or payload.get("user_id")
                user_name = payload.get("name", "")
            except Exception:
                raise HTTPException(status_code=401, detail="无效的认证令牌")

    if not user_id:
        raise HTTPException(status_code=401, detail="缺少用户身份信息")

    return {"user_id": user_id, "user_name": user_name}
