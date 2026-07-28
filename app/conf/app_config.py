import os
from dataclasses import dataclass
from pathlib import Path

from omegaconf import OmegaConf


@dataclass
class File:
    enable: bool
    level: str
    path: str
    rotation: str
    retention: str


@dataclass
class Console:
    enable: bool
    level: str


@dataclass
class LoggingConfig:
    file: File
    console: Console


@dataclass
class DBConfig:
    host: str
    port: int
    user: str
    password: str
    database: str


@dataclass
class QdrantConfig:
    host: str
    port: int
    embedding_size: int


@dataclass
class EmbeddingConfig:
    host: str
    port: int
    model: str


@dataclass
class ESConfig:
    host: str
    port: int
    index_name: str


@dataclass
class RedisConfig:
    host: str
    port: int
    db: int
    password: str
    enabled: bool


@dataclass
class SQLSecurityConfig:
    max_result_rows: int
    statement_timeout_ms: int
    blacklist_keywords: list[str]
    injection_patterns: list[str]


@dataclass
class SecurityConfig:
    sql: SQLSecurityConfig


@dataclass
class EvaluationConfig:
    datasets_dir: str
    reports_dir: str


@dataclass
class MetricsConfig:
    enabled: bool


@dataclass
class MonitoringConfig:
    service_name: str
    otlp_endpoint: str
    metrics: MetricsConfig


@dataclass
class JWTConfig:
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int


@dataclass
class AppConfig:
    logging: LoggingConfig
    db_meta: DBConfig
    db_dw: DBConfig
    qdrant: QdrantConfig
    embedding: EmbeddingConfig
    es: ESConfig
    redis: RedisConfig
    security: SecurityConfig
    evaluation: EvaluationConfig
    monitoring: MonitoringConfig
    # jwt: JWTConfig


_config_name = os.getenv("APP_CONFIG", "app_config.yaml")
config_file = Path(__file__).parents[2] / 'conf' / _config_name
context = OmegaConf.load(config_file)
schema = OmegaConf.structured(AppConfig)
app_config: AppConfig = OmegaConf.to_object(OmegaConf.merge(schema, context))
