from sqlalchemy import Column, String
from sqlalchemy.orm import Mapped

from app.models.base import Base


class ColumnMetricMySQL(Base):
    __tablename__ = "column_metric"

    column_id: Mapped[str] = Column(String(64), primary_key=True)
    metric_id: Mapped[str] = Column(String(64), primary_key=True)
