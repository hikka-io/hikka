from sqlalchemy.dialects.postgresql import JSONB
from ..mixins import CreatedMixin, UpdatedMixin
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy.orm import Mapped
from sqlalchemy import ForeignKey
from sqlalchemy import Index
from ..base import Base


class Digest(Base, CreatedMixin, UpdatedMixin):
    __tablename__ = "service_digests"

    data: Mapped[dict] = mapped_column(JSONB, default=dict)
    private: Mapped[bool] = mapped_column(default=True)
    name: Mapped[str] = mapped_column(index=True)

    user_id = mapped_column(ForeignKey("service_users.id"))
    user: Mapped["User"] = relationship(foreign_keys=[user_id])

    # Container has same user and name as its digest
    container: Mapped["CommentContainer"] = relationship(
        primaryjoin=(
            "and_("
            "CommentContainer.user_id == Digest.user_id, "
            "CommentContainer.name == Digest.name)"
        ),
        foreign_keys="[CommentContainer.user_id, CommentContainer.name]",
        uselist=False,
        viewonly=True,
    )

    __table_args__ = (
        Index("idx_user_digest_lookup", "user_id", "name", unique=True),
    )
