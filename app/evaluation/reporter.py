import json
from datetime import datetime
from pathlib import Path

from app.evaluation.models import EvalResult


def generate_report(results: list[EvalResult], dataset_name: str, output_dir: str) -> str:
    from app.conf.app_config import app_config
    output_path = Path(output_dir)
    if not output_path.is_absolute():
        output_path = Path(__file__).parents[2] / output_dir
    output_path.mkdir(parents=True, exist_ok=True)

    total = len(results)
    passed = sum(1 for r in results if r.passed)
    exec_success = sum(1 for r in results if r.execution_success)
    exact_matches = sum(1 for r in results if r.sql_exact_match)
    avg_latency = sum(r.latency_ms for r in results) / total if total > 0 else 0
    avg_precision = sum(r.recall_precision for r in results) / total if total > 0 else 0
    avg_recall = sum(r.recall_recall for r in results) / total if total > 0 else 0
    avg_metric_recall = sum(r.metric_recall for r in results) / total if total > 0 else 0

    report = {
        "dataset": dataset_name,
        "generated_at": datetime.now().isoformat(),
        "summary": {
            "total_questions": total,
            "passed": passed,
            "pass_rate": f"{passed / total * 100:.1f}%" if total > 0 else "N/A",
            "execution_success_rate": f"{exec_success / total * 100:.1f}%" if total > 0 else "N/A",
            "exact_sql_match_rate": f"{exact_matches / total * 100:.1f}%" if total > 0 else "N/A",
            "avg_latency_ms": f"{avg_latency:.0f}",
            "avg_recall_precision": f"{avg_precision:.3f}",
            "avg_recall_recall": f"{avg_recall:.3f}",
            "avg_metric_recall": f"{avg_metric_recall:.3f}",
        },
        "details": [
            {
                "question_id": r.question_id,
                "query": r.query,
                "generated_sql": r.generated_sql,
                "execution_success": r.execution_success,
                "execution_error": r.execution_error,
                "result_row_count": r.result_row_count,
                "sql_exact_match": r.sql_exact_match,
                "recall_precision": r.recall_precision,
                "recall_recall": r.recall_recall,
                "metric_recall": r.metric_recall,
                "retrieved_tables": r.retrieved_tables,
                "latency_ms": r.latency_ms,
                "passed": r.passed,
            }
            for r in results
        ],
    }

    report_file = output_path / f"report_{dataset_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    md_file = output_path / f"report_{dataset_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    with open(md_file, "w", encoding="utf-8") as f:
        f.write(f"# Evaluation Report: {dataset_name}\n\n")
        f.write(f"Generated: {report['generated_at']}\n\n")
        f.write("## Summary\n\n")
        for k, v in report["summary"].items():
            f.write(f"- **{k}**: {v}\n")
        f.write("\n## Details\n\n")
        for d in report["details"]:
            status = "✅" if d["passed"] else "❌"
            f.write(f"### {status} {d['question_id']}: {d['query']}\n")
            f.write(f"- Generated SQL: `{d['generated_sql']}`\n")
            f.write(f"- Execution: {'OK' if d['execution_success'] else d['execution_error']}\n")
            f.write(f"- Rows: {d['result_row_count']}, Latency: {d['latency_ms']}ms\n")
            f.write(f"- SQL exact match: {d['sql_exact_match']}\n")
            f.write(f"- Recall P={d['recall_precision']:.2f} R={d['recall_recall']:.2f} metric_R={d['metric_recall']:.2f}\n")
            f.write(f"- Retrieved tables: {', '.join(d.get('retrieved_tables', []))}\n\n")

    return str(report_file)
