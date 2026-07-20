from sqlalchemy import Column, String, Text, JSON
from sqlalchemy.orm import Mapped

from app.models.base import Base


class ColumnInfoMySQL(Base):
    __tablename__ = "column_info"

    id: Mapped[str] = Column(String(64), primary_key=True)
    name: Mapped[str] = Column(String(128))
    type: Mapped[str] = Column(String(64))
    role: Mapped[str] = Column(String(32))
    examples: Mapped[list] = Column(JSON)
    description: Mapped[str] = Column(Text)
    alias: Mapped[list] = Column(JSON)
    table_id: Mapped[str] = Column(String(64))
