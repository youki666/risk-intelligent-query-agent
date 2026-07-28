from datetime import date

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState, DateInfoState, DBInfoState
from app.core.log import logger

_db_info_cache: dict | None = None


async def add_extra_context(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    step = "添加额外上下文"
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        global _db_info_cache

        today = date.today()
        date_info = DateInfoState(
            date=today.strftime("%Y-%m-%d"),
            weekday=today.strftime("%A"),
            quarter=f"Q{(today.month - 1) // 3 + 1}",
        )

        # db_info 是常量，启动后缓存，避免每次查询都查一次数据库
        if _db_info_cache is None:
            dw_mysql_repository = runtime.context["dw_mysql_repository"]
            db = await dw_mysql_repository.get_db_info()
            _db_info_cache = {"dialect": db["dialect"], "version": db["version"]}

        db_info = DBInfoState(**_db_info_cache)
        logger.info(f"数据库信息：{db_info}")

        writer({"type": "progress", "step": step, "status": "success"})
        return {"date_info": date_info, "db_info": db_info}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
