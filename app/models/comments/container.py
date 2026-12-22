from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped
from sqlalchemy import String
from sqlalchemy import Index
from ..base import Base

from ..mixins import (
    CommentContentMixin,
    CreatedMixin,
    UpdatedMixin,
)


# Gives comments to pages which have no content of their own
class CommentContainer(
    CommentContentMixin,
    CreatedMixin,
    UpdatedMixin,
    Base,
):
    __tablename__ = "service_comment_containers"

    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    container_type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(64))

    user_id = mapped_column(ForeignKey("service_users.id"))
    user: Mapped["User"] = relationship(foreign_keys=[user_id])

    # Containers without user can't share name either
    __table_args__ = (
        Index(
            "ix_comment_containers_lookup",
            "user_id",
            "name",
            postgresql_nulls_not_distinct=True,
            unique=True,
        ),
    )

    @hybrid_property
    def slug(self):
        return str(self.reference)

    @hybrid_property
    def data_type(self):
        return "container"
