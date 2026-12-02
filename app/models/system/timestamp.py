from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import Mapped
from sqlalchemy import String
from datetime import datetime
from ..base import Base
from uuid import UUID


class SystemTimestamp(Base):
    __tablename__ = "service_system_timestamps"

    name: Mapped[str] = mapped_column(String(64), index=True, unique=True)
    last_log_id: Mapped[UUID] = mapped_column(nullable=True)
    timestamp: Mapped[datetime]
