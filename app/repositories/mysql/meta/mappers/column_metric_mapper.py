from app.entities.column_metric import ColumnMetric
from app.models.column_metric import ColumnMetricMySQL


class ColumnMetricMapper:
    @staticmethod
    def to_model(entity: ColumnMetric) -> ColumnMetricMySQL:
        return ColumnMetricMySQL(
            column_id=entity.column_id,
            metric_id=entity.metric_id,
        )

    @staticmethod
    def to_entity(model: ColumnMetricMySQL) -> ColumnMetric:
        return ColumnMetric(
            column_id=model.column_id,
            metric_id=model.metric_id,
        )
