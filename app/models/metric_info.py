from sqlalchemy import Column, String, Text, JSON
from sqlalchemy.orm import Mapped

from app.models.base import Base


class MetricInfoMySQL(Base):
    __tablename__ = "metric_info"

    id: Mapped[str] = Column(String(64), primary_key=True)
    name: Mapped[str] = Column(String(128))
    description: Mapped[str] = Column(Text)
    relevant_columns: Mapped[list] = Column(JSON)
    alias: Mapped[list] = Column(JSON)
