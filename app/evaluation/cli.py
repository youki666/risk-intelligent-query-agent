"""CLI entry point for running evaluations against the full LangGraph pipeline."""
import asyncio

import click

from app.clients.embedding_client_manager import embedding_client_manager
from app.clients.es_client_manager import es_client_manager
from app.clients.mysql_client_manager import (
    dw_mysql_client_manager,
    meta_mysql_client_manager,
)
from app.clients.qdrant_client_manager import qdrant_client_manager
from app.conf.app_config import app_config
from app.evaluation.dataset_loader import load_dataset
from app.evaluation.reporter import generate_report
from app.evaluation.runner import EvalRunner
from app.repositories.es.entity_es_repository import EntityESRepository
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMySQLRepository
from app.repositories.mysql.meta.permission_repository import PermissionRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.entity_qdrant_repository import EntityQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.services.permission_service import PermissionService


@click.command()
@click.option("--dataset", required=True, help="Path to dataset YAML file")
@click.option("--output", default=None, help="Output directory for reports")
@click.option("--user", default="lisi", help="User ID whose permissions to use for evaluation")
def run_eval(dataset: str, output: str, user: str):
    """Run evaluation questions through the full query pipeline."""
    output_dir = output or app_config.evaluation.reports_dir
    asyncio.run(_run(dataset, output_dir, user))


async def _run(dataset_path: str, output_dir: str, user_id: str):
    # Init all clients (same as lifespan)
    qdrant_client_manager.init()
    embedding_client_manager.init()
    es_client_manager.init()
    meta_mysql_client_manager.init()
    dw_mysql_client_manager.init()

    try:
        async with (
            meta_mysql_client_manager.session_factory() as meta_session,
            dw_mysql_client_manager.session_factory() as dw_session,
        ):
            meta_repo = MetaMySQLRepository(meta_session)
            perm_repo = PermissionRepository(meta_session)
            dw_repo = DWMySQLRepository(dw_session)

            col_qdrant = ColumnQdrantRepository(qdrant_client_manager.client)
            metric_qdrant = MetricQdrantRepository(qdrant_client_manager.client)
            entity_qdrant = EntityQdrantRepository(qdrant_client_manager.client)
            val_es = ValueESRepository(es_client_manager.client)
            entity_es = EntityESRepository(es_client_manager.client)
            emb_client = embedding_client_manager.client

            # Resolve permission context for the eval user
            perm_service = PermissionService(perm_repo)
            perm_context = await perm_service.resolve_permission(user_id, user_id)

            runner = EvalRunner(
                embedding_client=emb_client,
                column_qdrant_repository=col_qdrant,
                metric_qdrant_repository=metric_qdrant,
                value_es_repository=val_es,
                entity_es_repository=entity_es,
                entity_qdrant_repository=entity_qdrant,
                meta_mysql_repository=meta_repo,
                dw_mysql_repository=dw_repo,
                permission_repository=perm_repo,
                permission_context=perm_context,
            )

            questions = load_dataset(dataset_path)
            dataset_name = dataset_path.rsplit("/", 1)[-1].replace(".yaml", "").replace(".yml", "")

            click.echo(f"Loaded {len(questions)} questions from {dataset_name}")
            click.echo(f"Running as user: {user_id} (roles: {perm_context.roles})")
            click.echo("---")

            results = []
            for i, q in enumerate(questions, 1):
                label = f"[{i}/{len(questions)}]"
                click.echo(f"  {label} {q.id}: {q.query[:60]}…")
                result = await runner.run_single(q)
                results.append(result)
                status = "PASS" if result.passed else "FAIL"
                click.echo(
                    f"       {status} | SQL exact: {result.sql_exact_match} | "
                    f"P={result.recall_precision:.2f} R={result.recall_recall:.2f} | "
                    f"rows={result.result_row_count} | {result.latency_ms}ms"
                )

            report_path = generate_report(results, dataset_name, output_dir)
            click.echo(f"\nReport saved to: {report_path}")
    finally:
        await qdrant_client_manager.close()
        await es_client_manager.close()
        await meta_mysql_client_manager.close()
        await dw_mysql_client_manager.close()
