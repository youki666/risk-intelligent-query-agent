from app.entities.table_info import TableInfo
from app.models.table_info import TableInfoMySQL


class TableInfoMapper:
    @staticmethod
    def to_model(entity: TableInfo) -> TableInfoMySQL:
        return TableInfoMySQL(
            id=entity.id,
            name=entity.name,
            role=entity.role,
            description=entity.description,
        )

    @staticmethod
    def to_entity(model: TableInfoMySQL) -> TableInfo:
        return TableInfo(
            id=model.id,
            name=model.name,
            role=model.role,
            description=model.description,
        )
