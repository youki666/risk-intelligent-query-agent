from app.repositories.mysql.meta.session_repository import SessionRepository


class SessionService:
    def __init__(self, session_repository: SessionRepository):
        self.repo = session_repository

    async def create_session(self, user_id: str, title: str = "") -> str:
        return await self.repo.create_session(user_id, title)

    async def get_sessions(self, user_id: str) -> list[dict]:
        return await self.repo.get_sessions_by_user(user_id)

    async def get_history(self, session_id: str) -> list[dict]:
        return await self.repo.get_messages_by_session(session_id)

    async def add_message(self, session_id: str, role: str, content: str,
                          sql: str = "", result_summary: str = ""):
        await self.repo.insert_message(session_id, role, content, sql, result_summary)
        # Auto-title: use first 10 characters of the user message as title
        if role == "user":
            title = content[:10] + ("…" if len(content) > 10 else "")
            await self.repo.update_title(session_id, title)

    async def delete_session(self, session_id: str):
        await self.repo.delete_session(session_id)

    async def get_conversation_context(self, session_id: str) -> str:
        messages = await self.repo.get_messages_by_session(session_id)
        if not messages:
            return ""

        lines = []
        for msg in messages[-6:]:  # Last 6 messages for context
            if msg["role"] == "user":
                lines.append(f"用户：{msg['content']}")
            else:
                sql_info = f" [SQL: {msg['sql']}]" if msg.get("sql") else ""
                result_info = f" [结果: {msg.get('result_summary', '')}]" if msg.get("result_summary") else ""
                lines.append(f"助手：{msg['content']}{sql_info}{result_info}")
        return "\n".join(lines)
