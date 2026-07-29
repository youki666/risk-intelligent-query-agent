from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_username(self, username: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create_user(
        self, user_id: str, username: str, password_hash: str, display_name: str
    ) -> User:
        user = User(
            user_id=user_id,
            username=username,
            password_hash=password_hash,
            display_name=display_name,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user
