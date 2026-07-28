from sqlalchemy import Column, String, Text
from sqlalchemy.orm import Mapped

from app.models.base import Base


class TableInfoMySQL(Base):
    __tablename__ = "table_info"

    id: Mapped[str] = Column(String(64), primary_key=True)
    name: Mapped[str] = Column(String(128))
    role: Mapped[str] = Column(String(32))
    description: Mapped[str] = Column(Text)
