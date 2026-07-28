class RecallEvaluator:
    """Evaluate metadata recall quality."""

    @staticmethod
    def compute_precision(retrieved: list[str], expected: list[str]) -> float:
        if not retrieved:
            return 0.0
        retrieved_set = set(retrieved)
        expected_set = set(expected)
        intersection = retrieved_set & expected_set
        return len(intersection) / len(retrieved_set)

    @staticmethod
    def compute_recall(retrieved: list[str], expected: list[str]) -> float:
        if not expected:
            return 1.0
        retrieved_set = set(retrieved)
        expected_set = set(expected)
        intersection = retrieved_set & expected_set
        return len(intersection) / len(expected_set)

    @staticmethod
    def extract_table_names(table_infos: list[dict]) -> list[str]:
        return [t.get("name", "") for t in table_infos]

    @staticmethod
    def extract_metric_names(metric_infos: list[dict]) -> list[str]:
        return [m.get("name", "") for m in metric_infos]
