from app.entities.column_info import ColumnInfo
from app.models.column_info import ColumnInfoMySQL


class ColumnInfoMapper:
    @staticmethod
    def to_model(entity: ColumnInfo) -> ColumnInfoMySQL:
        return ColumnInfoMySQL(
            id=entity.id,
            name=entity.name,
            type=entity.type,
            role=entity.role,
            examples=entity.examples,
            description=entity.description,
            alias=entity.alias,
            table_id=entity.table_id,
        )

    @staticmethod
    def to_entity(model: ColumnInfoMySQL) -> ColumnInfo:
        return ColumnInfo(
            id=model.id,
            name=model.name,
            type=model.type,
            role=model.role,
            examples=model.examples or [],
            description=model.description,
            alias=model.alias or [],
            table_id=model.table_id,
        )
