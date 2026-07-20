from app.entities.metric_info import MetricInfo
from app.models.metric_info import MetricInfoMySQL


class MetricInfoMapper:
    @staticmethod
    def to_model(entity: MetricInfo) -> MetricInfoMySQL:
        return MetricInfoMySQL(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            relevant_columns=entity.relevant_columns,
            alias=entity.alias,
        )

    @staticmethod
    def to_entity(model: MetricInfoMySQL) -> MetricInfo:
        return MetricInfo(
            id=model.id,
            name=model.name,
            description=model.description,
            relevant_columns=model.relevant_columns or [],
            alias=model.alias or [],
        )
