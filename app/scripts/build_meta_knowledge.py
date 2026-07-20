"""
风控元数据知识库构建脚本

把 conf/meta_config.yaml 中定义的表、字段、指标元数据写入：
- MySQL meta 库（结构化查询 + 权限表已有初始化数据）
- Qdrant（字段向量、指标向量、实体向量检索）
- Elasticsearch（字段取值全文检索、风控实体全文检索）
"""

import argparse
import asyncio
from typing import Any

from app.clients.embedding_client_manager import embedding_client_manager
from app.clients.es_client_manager import es_client_manager
from app.clients.mysql_client_manager import (
    dw_mysql_client_manager,
    meta_mysql_client_manager,
)
from app.clients.qdrant_client_manager import qdrant_client_manager
from app.conf.meta_config import MetaConfig, meta_config
from app.entities.column_info import ColumnInfo
from app.entities.entity_info import EntityInfo
from app.entities.metric_info import MetricInfo
from app.entities.table_info import TableInfo
from app.entities.column_metric import ColumnMetric
from app.entities.value_info import ValueInfo
from app.repositories.es.entity_es_repository import EntityESRepository
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.entity_qdrant_repository import EntityQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository


def _col_id(table_name: str, col_name: str) -> str:
    return f"{table_name}.{col_name}"


def _metric_id(metric_name: str, relevant_columns: list[str]) -> str:
    """从 relevant_columns 首列推导指标归属表，生成 表名.指标名 格式的 ID"""
    if relevant_columns:
        first = relevant_columns[0]
        if "." in first:
            return f"{first.split('.')[0]}.{metric_name}"
    return metric_name


def _build_column_entity(col: Any, table_name: str) -> ColumnInfo:
    return ColumnInfo(
        id=_col_id(table_name, col.name),
        name=col.name,
        type=col.type,
        role=col.role,
        examples=list(col.examples) if col.examples else [],
        description=col.description,
        alias=list(col.alias) if col.alias else [],
        table_id=table_name,
    )


# ---- 风控实体测试数据 ----
RISK_ENTITIES = [
    {"entity_type": "CUSTOMER", "entity_value": "陈强", "entity_name": "陈强(HZ001)", "risk_level": "high", "source": "冻结账户"},
    {"entity_type": "CUSTOMER", "entity_value": "彭磊", "entity_name": "彭磊(HZ001)", "risk_level": "high", "source": "休眠账户大额"},
    {"entity_type": "CUSTOMER", "entity_value": "赵敏", "entity_name": "赵敏(SZ001)", "risk_level": "high", "source": "对倒交易"},
    {"entity_type": "CUSTOMER", "entity_value": "韩丽", "entity_name": "韩丽(CD001)", "risk_level": "medium", "source": "尾市拉升"},
    {"entity_type": "SECURITY", "entity_value": "600666", "entity_name": "*ST瑞德", "risk_level": "high", "source": "ST股票"},
    {"entity_type": "SECURITY", "entity_value": "002069", "entity_name": "獐子岛", "risk_level": "high", "source": "高风险标的"},
    {"entity_type": "SECURITY", "entity_value": "600519", "entity_name": "贵州茅台", "risk_level": "normal", "source": "自营标的"},
    {"entity_type": "SECURITY", "entity_value": "601166", "entity_name": "兴业银行", "risk_level": "normal", "source": "自营标的"},
    {"entity_type": "SECURITY", "entity_value": "601398", "entity_name": "工商银行", "risk_level": "normal", "source": "自营标的"},
    {"entity_type": "BRANCH", "entity_value": "BJ003", "entity_name": "北京中关村营业部", "risk_level": "normal", "source": "营业部"},
    {"entity_type": "BRANCH", "entity_value": "SH001", "entity_name": "上海陆家嘴营业部", "risk_level": "normal", "source": "营业部"},
    {"entity_type": "BRANCH", "entity_value": "SZ001", "entity_name": "深圳福田营业部", "risk_level": "normal", "source": "营业部"},
]


async def build(clean: bool = False):
    qdrant_client_manager.init()
    embedding_client_manager.init()
    es_client_manager.init()
    meta_mysql_client_manager.init()

    async with meta_mysql_client_manager.session_factory() as meta_session:
        meta_repo = MetaMySQLRepository(meta_session)
        col_repo = ColumnQdrantRepository(qdrant_client_manager.client)
        metric_repo = MetricQdrantRepository(qdrant_client_manager.client)
        entity_qdrant_repo = EntityQdrantRepository(qdrant_client_manager.client)
        value_repo = ValueESRepository(es_client_manager.client)
        entity_es_repo = EntityESRepository(es_client_manager.client)

        if clean:
            print("清空旧数据...")
            await meta_repo.delete_all()
            await col_repo.delete_collection()
            await metric_repo.delete_collection()
            await entity_qdrant_repo.delete_collection()
            await value_repo.delete_index()
            await entity_es_repo.delete_index()

        # 确保所有集合/索引存在
        await col_repo.ensure_collection()
        await metric_repo.ensure_collection()
        await entity_qdrant_repo.ensure_collection()
        await value_repo.ensure_index()
        await entity_es_repo.ensure_index()

        config: MetaConfig = meta_config
        embedding_client = embedding_client_manager.client

        # ===== 1. 写入表元数据 =====
        table_infos = []
        for table in config.tables:
            table_infos.append(TableInfo(
                id=table.name,
                name=table.name,
                role=table.role,
                description=table.description,
            ))
        await meta_repo.save_table_infos(table_infos)
        await meta_session.commit()
        print(f"[表] 写入 {len(table_infos)} 张表元数据")

        # ===== 2. 写入字段元数据 + 向量化 + 字段取值收集 =====
        column_infos = []
        column_embeddings = []
        column_ids = []
        column_payloads = []
        value_infos = []

        for table in config.tables:
            for col in table.columns:
                entity = _build_column_entity(col, table.name)
                column_infos.append(entity)

                embedding_text = f"{col.name} {col.description} {' '.join(col.alias) if col.alias else ''}"
                embedding = await embedding_client.aembed_query(embedding_text)
                column_embeddings.append(embedding)
                column_ids.append(entity.id)
                column_payloads.append({
                    "id": entity.id, "name": entity.name, "type": entity.type,
                    "role": entity.role, "examples": entity.examples,
                    "description": entity.description, "alias": entity.alias,
                    "table_id": table.name,
                })

                for example in col.examples if col.examples else []:
                    value_infos.append(ValueInfo(
                        id=f"{table.name}.{col.name}.{example}",
                        value=str(example),
                        column_id=entity.id,
                    ))

        await meta_repo.save_column_infos(column_infos)
        await meta_session.commit()
        print(f"[字段] 写入 {len(column_infos)} 个字段元数据")

        await col_repo.upsert(column_ids, column_embeddings, column_payloads)
        print(f"[字段向量] 向量化 {len(column_ids)} 个字段")

        if value_infos:
            await value_repo.index(value_infos)
            print(f"[字段取值] 写入 {len(value_infos)} 条到 ES")

        # ===== 3. 写入指标元数据 + 向量化 =====
        metric_infos = []
        metric_embeddings = []
        metric_ids = []
        metric_payloads = []

        for metric in config.metrics:
            relevant_cols = list(metric.relevant_columns) if metric.relevant_columns else []
            metric_id = _metric_id(metric.name, relevant_cols)
            entity = MetricInfo(
                id=metric_id, name=metric.name, description=metric.description,
                relevant_columns=relevant_cols,
                alias=list(metric.alias) if metric.alias else [],
            )
            metric_infos.append(entity)
            embedding_text = f"{metric.name} {metric.description} {' '.join(metric.alias) if metric.alias else ''}"
            embedding = await embedding_client.aembed_query(embedding_text)
            metric_embeddings.append(embedding)
            metric_ids.append(metric_id)
            metric_payloads.append({
                "id": entity.id, "name": entity.name, "description": entity.description,
                "relevant_columns": entity.relevant_columns, "alias": entity.alias,
            })

        await meta_repo.save_metric_infos(metric_infos)
        await meta_session.commit()
        print(f"[指标] 写入 {len(metric_infos)} 个指标元数据")

        await metric_repo.upsert(metric_ids, metric_embeddings, metric_payloads)
        print(f"[指标向量] 向量化 {len(metric_ids)} 个指标")

        # ===== 3.5 写入指标-字段关联 =====
        column_metrics = []
        for metric in config.metrics:
            relevant_cols = list(metric.relevant_columns) if metric.relevant_columns else []
            metric_id = _metric_id(metric.name, relevant_cols)
            for col_ref in relevant_cols:
                if "." in col_ref:
                    table_name, col_name = col_ref.split(".", 1)
                    column_id = f"{table_name}.{col_name}"
                else:
                    column_id = col_ref
                column_metrics.append(ColumnMetric(column_id=column_id, metric_id=metric_id))

        if column_metrics:
            await meta_repo.save_column_metrics(column_metrics)
            await meta_session.commit()
            print(f"[指标关联] 写入 {len(column_metrics)} 条指标-字段关联")

        # ===== 4. 写入风控实体数据（ES全文检索 + Qdrant向量检索）=====
        entity_infos = []
        entity_embeddings = []
        entity_ids = []
        entity_payloads = []

        for ent in RISK_ENTITIES:
            entity_id = f"{ent['entity_type']}.{ent['entity_value']}"
            entity = EntityInfo(
                id=entity_id,
                entity_type=ent["entity_type"],
                entity_value=ent["entity_value"],
                entity_name=ent["entity_name"],
                risk_level=ent["risk_level"],
                source=ent["source"],
            )
            entity_infos.append(entity)

            embedding_text = f"{ent['entity_value']} {ent['entity_name']} {ent['entity_type']} {ent['risk_level']} {ent['source']}"
            embedding = await embedding_client.aembed_query(embedding_text)
            entity_embeddings.append(embedding)
            entity_ids.append(entity_id)
            entity_payloads.append({
                "id": entity.id, "entity_type": entity.entity_type,
                "entity_value": entity.entity_value, "entity_name": entity.entity_name,
                "risk_level": entity.risk_level, "source": entity.source,
            })

        if entity_infos:
            await entity_es_repo.index(entity_infos)
            print(f"[风控实体] 写入 {len(entity_infos)} 条到 ES")

        if entity_ids:
            await entity_qdrant_repo.upsert(entity_ids, entity_embeddings, entity_payloads)
            print(f"[实体向量] 向量化 {len(entity_ids)} 个风控实体")

        print("\n===== 知识库构建完成 =====")
        print(f"  表元数据: {len(table_infos)} 张")
        print(f"  字段元数据: {len(column_infos)} 个")
        print(f"  字段取值: {len(value_infos)} 条")
        print(f"  指标: {len(metric_infos)} 个")
        print(f"  风控实体: {len(entity_infos)} 个")

    await qdrant_client_manager.close()
    await es_client_manager.close()
    await meta_mysql_client_manager.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="构建风控元数据知识库")
    parser.add_argument("--clean", "-c", action="store_true", help="清空旧的 Qdrant 集合和 ES 索引后重建")
    args = parser.parse_args()
    asyncio.run(build(clean=args.clean))
