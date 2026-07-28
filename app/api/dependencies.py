from typing import Annotated

from fastapi import Depends
from langchain_huggingface import HuggingFaceEndpointEmbeddings
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.embedding_client_manager import embedding_client_manager
from app.clients.es_client_manager import es_client_manager
from app.clients.mysql_client_manager import (
    dw_mysql_client_manager,
    meta_mysql_client_manager,
)
from app.clients.qdrant_client_manager import qdrant_client_manager
from app.repositories.es.entity_es_repository import EntityESRepository
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.repositories.mysql.meta.session_repository import SessionRepository
from app.repositories.mysql.meta.user_repository import UserRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.entity_qdrant_repository import EntityQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.services.permission_service import PermissionService
from app.services.query_service import QueryService
from app.services.auth_service import AuthService
from app.services.session_service import SessionService


async def get_meta_session():
    async with meta_mysql_client_manager.session_factory() as meta_session:
        yield meta_session


async def get_meta_mysql_repository(
    session: Annotated[AsyncSession, Depends(get_meta_session)],
) -> MetaMySQLRepository:
    return MetaMySQLRepository(session)


async def get_permission_repository(
    session: Annotated[AsyncSession, Depends(get_meta_session)],
) -> PermissionRepository:
    return PermissionRepository(session)


async def get_permission_service(
    perm_repo: Annotated[PermissionRepository, Depends(get_permission_repository)],
) -> PermissionService:
    return PermissionService(perm_repo)


async def get_embedding_client() -> HuggingFaceEndpointEmbeddings:
    return embedding_client_manager.client


async def get_dw_session():
    async with dw_mysql_client_manager.session_factory() as dw_session:
        yield dw_session


async def get_dw_mysql_repository(
    session: Annotated[AsyncSession, Depends(get_dw_session)],
) -> DWMySQLRepository:
    return DWMySQLRepository(session)


async def get_column_qdrant_repository() -> ColumnQdrantRepository:
    return ColumnQdrantRepository(qdrant_client_manager.client)


async def get_metric_qdrant_repository() -> MetricQdrantRepository:
    return MetricQdrantRepository(qdrant_client_manager.client)


async def get_entity_qdrant_repository() -> EntityQdrantRepository:
    return EntityQdrantRepository(qdrant_client_manager.client)


async def get_value_es_repository() -> ValueESRepository:
    return ValueESRepository(es_client_manager.client)


async def get_entity_es_repository() -> EntityESRepository:
    return EntityESRepository(es_client_manager.client)


async def get_session_repository(
    session: Annotated[AsyncSession, Depends(get_meta_session)],
) -> SessionRepository:
    return SessionRepository(session)


async def get_session_service(
    session_repo: Annotated[SessionRepository, Depends(get_session_repository)],
) -> SessionService:
    return SessionService(session_repo)


async def get_user_repository(
    session: Annotated[AsyncSession, Depends(get_meta_session)],
) -> UserRepository:
    return UserRepository(session)


async def get_auth_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> AuthService:
    return AuthService(user_repo)


async def get_query_service(
    meta_mysql_repository: Annotated[MetaMySQLRepository, Depends(get_meta_mysql_repository)],
    embedding_client: Annotated[HuggingFaceEndpointEmbeddings, Depends(get_embedding_client)],
    dw_mysql_repository: Annotated[DWMySQLRepository, Depends(get_dw_mysql_repository)],
    column_qdrant_repository: Annotated[ColumnQdrantRepository, Depends(get_column_qdrant_repository)],
    metric_qdrant_repository: Annotated[MetricQdrantRepository, Depends(get_metric_qdrant_repository)],
    value_es_repository: Annotated[ValueESRepository, Depends(get_value_es_repository)],
    entity_es_repository: Annotated[EntityESRepository, Depends(get_entity_es_repository)],
    entity_qdrant_repository: Annotated[EntityQdrantRepository, Depends(get_entity_qdrant_repository)],
    permission_repository: Annotated[PermissionRepository, Depends(get_permission_repository)],
) -> QueryService:
    return QueryService(
        meta_mysql_repository=meta_mysql_repository,
        embedding_client=embedding_client,
        dw_mysql_repository=dw_mysql_repository,
        column_qdrant_repository=column_qdrant_repository,
        metric_qdrant_repository=metric_qdrant_repository,
        value_es_repository=value_es_repository,
        entity_es_repository=entity_es_repository,
        entity_qdrant_repository=entity_qdrant_repository,
        permission_repository=permission_repository,
    )
