import os
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.conf.app_config import app_config
from app.repositories.mysql.meta.user_repository import UserRepository


from dotenv import load_dotenv

load_dotenv(verbose=True)


class AuthService:
    jwt_secret_key = os.getenv("JWY_SECRET_KEY")
    jwt_algorithm = os.getenv("JWY_ALGORITHM", "HS256")
    jwt_access_token_expire_minutes = int(os.getenv("JWT_TOKEN_EXPIRE_MINUTES", 480))

    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )

    @staticmethod
    def hash_password(password: str) -> str:
        return bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode()

    async def authenticate(self, username: str, password: str) -> dict | None:
        user = await self.user_repo.get_by_username(username)
        if not user or not user.is_active:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return {
            "user_id": user.user_id,
            "username": user.username,
            "display_name": user.display_name,
        }

    def create_access_token(self, user_id: str, display_name: str) -> tuple[str, int]:
        now = datetime.now(timezone.utc)
        expire_minutes = self.jwt_access_token_expire_minutes
        expire = now + timedelta(minutes=expire_minutes)
        payload = {
            "sub": user_id,
            "name": display_name,
            "iat": now,
            "exp": expire,
        }
        token = jwt.encode(
            payload,
            self.jwt_secret_key,
            algorithm=self.jwt_algorithm,
        )
        return token, expire_minutes * 60


    @classmethod
    def decode_token(cls, token: str) -> dict:
        payload = jwt.decode(
            token,
            cls.jwt_secret_key,
            algorithms=[cls.jwt_algorithm],
        )
        user_id = payload.get("sub")
        user_name = payload.get("name", "")
        if not user_id:
            raise JWTError("token 中缺少 sub 字段")
        return {"user_id": user_id, "user_name": user_name}
