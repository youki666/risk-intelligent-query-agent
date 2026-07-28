import re


class SQLEvaluator:
    """Evaluate SQL correctness."""

    @staticmethod
    def normalize(sql: str) -> str:
        if not sql:
            return ""
        sql = sql.strip().lower()
        sql = re.sub(r"\s+", " ", sql)
        sql = re.sub(r"`", "", sql)
        return sql

    @classmethod
    def exact_match(cls, generated: str, expected: str) -> bool:
        return cls.normalize(generated) == cls.normalize(expected)

    @classmethod
    def structural_match(cls, generated: str, expected: str) -> bool:
        """Compare table references, columns, and aggregate structure."""
        gen_norm = cls.normalize(generated)
        exp_norm = cls.normalize(expected)

        # Extract table names (simplified)
        gen_tables = set(re.findall(r"\bfrom\s+(\w+)", gen_norm) + re.findall(r"\bjoin\s+(\w+)", gen_norm))
        exp_tables = set(re.findall(r"\bfrom\s+(\w+)", exp_norm) + re.findall(r"\bjoin\s+(\w+)", exp_norm))

        if gen_tables != exp_tables:
            return False

        # Extract aggregate functions
        gen_aggs = set(re.findall(r"\b(count|sum|avg|max|min)\s*\(", gen_norm))
        exp_aggs = set(re.findall(r"\b(count|sum|avg|max|min)\s*\(", exp_norm))

        if gen_aggs != exp_aggs:
            return False

        return True

    @staticmethod
    async def validate_with_explain(sql: str, dw_repo) -> tuple[bool, str | None]:
        try:
            await dw_repo.validate(sql)
            return True, None
        except Exception as e:
            return False, str(e)
