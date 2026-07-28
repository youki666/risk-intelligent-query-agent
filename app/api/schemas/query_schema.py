from datetime import datetime

from pydantic import BaseModel


class QuerySchema(BaseModel):
    query: str
    session_id: str | None = None


class CreateSessionSchema(BaseModel):
    title: str | None = None


class SessionResponse(BaseModel):
    session_id: str
    title: str
    created_at: datetime  # ✅ 改为 datetime
    updated_at: datetime  # ✅ 改为 datetime
    message_count: int = 0
