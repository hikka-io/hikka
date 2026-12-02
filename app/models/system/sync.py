from app.models.mixins import CreatedMixin, UpdatedMixin
from sqlalchemy import ForeignKey, String, Index
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import Mapped
from app.models.base import Base
from datetime import datetime
from uuid import UUID


class SyncFailure(Base, CreatedMixin, UpdatedMixin):
    __tablename__ = "service_sync_failures"

    __table_args__ = (
        Index(
            "ix_service_sync_failures_log_action",
            "log_id",
            "action",
            unique=True,
        ),
    )

    log_id: Mapped[UUID] = mapped_column(ForeignKey("service_logs.id"))
    attempts: Mapped[int] = mapped_column(default=1)
    action: Mapped[str] = mapped_column(String(64))
    error: Mapped[str]


class SyncUpdate(Base, CreatedMixin, UpdatedMixin):
    __tablename__ = "service_sync_updates"

    __table_args__ = (
        Index(
            "ix_service_sync_updates_name_key",
            "name",
            "key",
            unique=True,
        ),
    )

    retry_after: Mapped[datetime] = mapped_column(nullable=True)
    error: Mapped[str] = mapped_column(nullable=True)
    attempts: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(64))
    key: Mapped[str] = mapped_column(String(64))
