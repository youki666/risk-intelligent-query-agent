from prometheus_client import Counter, Gauge, Histogram, generate_latest, REGISTRY

query_requests_total = Counter(
    "risk_query_requests_total",
    "Total number of query requests",
    ["status", "scene_code"],
)

query_latency_seconds = Histogram(
    "risk_query_latency_seconds",
    "Query processing latency in seconds",
    ["scene_code"],
    buckets=[0.1, 0.5, 1, 2, 5, 10, 30, 60],
)

cache_hits_total = Counter(
    "risk_query_cache_hits_total",
    "Total cache hits",
    ["cache_type"],
)

cache_misses_total = Counter(
    "risk_query_cache_misses_total",
    "Total cache misses",
    ["cache_type"],
)

sql_validation_failures_total = Counter(
    "risk_query_sql_validation_failures_total",
    "SQL validation failures",
    ["reason"],
)

active_sessions = Gauge(
    "risk_query_active_sessions",
    "Number of active streaming sessions",
)

result_rows_histogram = Histogram(
    "risk_query_result_rows",
    "Distribution of result row counts",
    buckets=[0, 10, 100, 500, 1000, 5000, 10000],
)


def get_metrics_response() -> bytes:
    return generate_latest(REGISTRY)
