from typing import TypedDict

from langchain_huggingface import HuggingFaceEndpointEmbeddings

from app.repositories.es.entity_es_repository import EntityESRepository
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.entity_qdrant_repository import EntityQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.security.permission_context import PermissionContext
from app.services.cache_service import CacheService
from app.services.session_service import SessionService


class DataAgentContext(TypedDict):
    """LangGraph Runtime 中传递的上下文对象"""

    column_qdrant_repository: ColumnQdrantRepository
    embedding_client: HuggingFaceEndpointEmbeddings
    metric_qdrant_repository: MetricQdrantRepository
    value_es_repository: ValueESRepository
    meta_mysql_repository: MetaMySQLRepository
    dw_mysql_repository: DWMySQLRepository

    # 风控新增
    entity_es_repository: EntityESRepository
    entity_qdrant_repository: EntityQdrantRepository
    permission_repository: PermissionRepository
    permission_context: PermissionContext

    # 缓存
    cache_service: CacheService

    # 多轮对话
    session_id: str
    session_service: "SessionService"
