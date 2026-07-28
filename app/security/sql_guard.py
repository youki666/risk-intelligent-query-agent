import re

from app.conf.app_config import app_config
from app.core.log import logger
import sqlparse


class SQLGuard:
    """SQL security checks — read-only enforcement, keyword blacklist, injection detection."""

    @classmethod
    def _normalize(cls, sql: str) -> str:
        return sql.strip()

    @classmethod
    def is_read_only(cls, sql: str) -> bool:
        """Reject any statement that is not a safe read-only operation."""
        # 解析SQL语句列表（支持多语句）
        parsed = sqlparse.parse(sql)
        for stmt in parsed:
            # 获取第一个token（通常是语句类型）
            first_token = stmt.get_type()  # 返回 'SELECT', 'INSERT', 'DELETE', etc.
            if first_token and first_token.upper() not in {"SELECT", "EXPLAIN", "DESCRIBE", "SHOW", "WITH"}:
                logger.warning(f"Blocked non-readonly statement: {first_token}")
                return False
        return True

    @classmethod
    def contains_blacklisted_keywords(cls, sql: str) -> list[str]:
        """Return list of blacklisted keywords found in SQL (word-boundary match)."""
        sql_upper = sql.upper()
        found = []
        for kw in app_config.security.sql.blacklist_keywords:
            if re.search(rf"\b{re.escape(kw)}\b", sql_upper):
                found.append(kw)
        if found:
            logger.warning(f"SQL rejected: blacklisted keywords found: {found}")
        return found

    @classmethod
    def detect_injection_patterns(cls, sql: str) -> list[str]:
        """Return list of injection patterns matched in SQL."""
        found = []
        for pattern in app_config.security.sql.injection_patterns:
            if re.search(pattern, sql, re.IGNORECASE):
                found.append(pattern)
        if found:
            logger.warning(f"SQL rejected: injection patterns detected: {found}")
        return found

    @classmethod
    def add_row_limit(cls, sql: str) -> str:
        """Append LIMIT clause if not already present."""
        sql_stripped = sql.strip().rstrip(";")
        if not re.search(r"\bLIMIT\s+\d+", sql_stripped, re.IGNORECASE):
            max_rows = app_config.security.sql.max_result_rows
            sql_stripped = f"{sql_stripped} LIMIT {max_rows}"
        return sql_stripped

    @classmethod
    def get_timeout_sql(cls) -> str:
        """Return SET SESSION statement for query timeout."""
        timeout = app_config.security.sql.statement_timeout_ms
        return f"SET SESSION max_execution_time = {timeout}"
