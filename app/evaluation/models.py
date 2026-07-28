from dataclasses import dataclass, field


@dataclass
class EvalQuestion:
    id: str
    query: str
    expected_sql: str | None = None
    expected_result_count: tuple[int, int] | None = None  # (min, max)
    expected_columns: list[str] | None = None
    expected_tables: list[str] | None = None
    expected_metrics: list[str] | None = None
    tags: list[str] = field(default_factory=list)


@dataclass
class EvalResult:
    question_id: str
    query: str
    generated_sql: str | None = None
    expected_sql: str | None = None
    execution_success: bool = False
    execution_error: str | None = None
    result_row_count: int = 0
    expected_row_count: tuple[int, int] | None = None
    sql_exact_match: bool = False
    recall_precision: float = 0.0
    recall_recall: float = 0.0
    metric_recall: float = 0.0
    retrieved_tables: list[str] = field(default_factory=list)
    latency_ms: int = 0
    passed: bool = False
