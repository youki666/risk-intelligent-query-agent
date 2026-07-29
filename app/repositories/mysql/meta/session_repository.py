from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class SessionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_session(self, user_id: str, title: str = "") -> str:
        import uuid
        session_id = str(uuid.uuid4())
        await self.session.execute(text(
            "INSERT INTO sys_session (session_id, user_id, title) VALUES (:sid, :uid, :title)"
        ), {"sid": session_id, "uid": user_id, "title": title})
        await self.session.commit()
        return session_id

    async def get_sessions_by_user(self, user_id: str) -> list[dict]:
        result = await self.session.execute(text(
            """SELECT s.session_id, s.user_id, s.title, s.created_at, s.updated_at,
                      COUNT(m.id) as message_count
               FROM sys_session s
               LEFT JOIN sys_session_message m ON s.session_id = m.session_id
               WHERE s.user_id = :uid
               GROUP BY s.session_id
               ORDER BY s.updated_at DESC"""
        ), {"uid": user_id})
        rows = result.fetchall()
        return [dict(row._mapping) for row in rows]

    async def get_messages_by_session(self, session_id: str) -> list[dict]:
        result = await self.session.execute(text(
            "SELECT id, session_id, role, content, `sql`, result_summary, created_at "
            "FROM sys_session_message WHERE session_id = :sid ORDER BY created_at ASC"
        ), {"sid": session_id})
        rows = result.fetchall()
        return [dict(row._mapping) for row in rows]

    async def insert_message(self, session_id: str, role: str, content: str,
                             sql: str = "", result_summary: str = ""):
        await self.session.execute(text(
            "INSERT INTO sys_session_message (session_id, role, content, `sql`, result_summary) "
            "VALUES (:sid, :role, :content, :sql, :summary)"
        ), {"sid": session_id, "role": role, "content": content,
            "sql": sql or "", "summary": result_summary or ""})
        # Update session timestamp
        await self.session.execute(text(
            "UPDATE sys_session SET updated_at = NOW() WHERE session_id = :sid"
        ), {"sid": session_id})
        await self.session.commit()

    async def delete_session(self, session_id: str):
        await self.session.execute(text(
            "DELETE FROM sys_session_message WHERE session_id = :sid"
        ), {"sid": session_id})
        await self.session.execute(text(
            "DELETE FROM sys_session WHERE session_id = :sid"
        ), {"sid": session_id})
        await self.session.commit()

    async def update_title(self, session_id: str, title: str):
        await self.session.execute(text(
            "UPDATE sys_session SET title = :title WHERE session_id = :sid"
        ), {"sid": session_id, "title": title})
        await self.session.commit()
