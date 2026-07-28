from pathlib import Path

import yaml

from app.evaluation.models import EvalQuestion


def load_dataset(path: str) -> list[EvalQuestion]:
    resolved = Path(path)
    if not resolved.is_absolute():
        # Resolve relative to project root (3 levels up from this file)
        project_root = Path(__file__).parents[2]
        resolved = project_root / path
    with open(resolved, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    questions = []
    for q in data.get("questions", []):
        questions.append(EvalQuestion(
            id=q["id"],
            query=q["query"],
            expected_sql=q.get("expected_sql"),
            expected_result_count=tuple(q["expected_result_count"]) if q.get("expected_result_count") else None,
            expected_columns=q.get("expected_columns"),
            expected_tables=q.get("expected_tables"),
            expected_metrics=q.get("expected_metrics"),
            tags=q.get("tags", []),
        ))
    return questions
