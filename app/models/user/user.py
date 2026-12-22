from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timedelta, UTC
from ..mixins import NeedsSearchUpdateMixin
from sqlalchemy.orm import query_expression
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy.orm import Mapped
from sqlalchemy import ForeignKey
from sqlalchemy import String
from sqlalchemy import Index
from sqlalchemy import text
from sqlalchemy import func
from ..base import Base


class User(Base, NeedsSearchUpdateMixin):
    __tablename__ = "service_users"

    email: Mapped[str] = mapped_column(String(255), nullable=True)

    # Same mailbox can have many addresses (dots, plus labels)
    email_normalized: Mapped[str] = mapped_column(
        String(255), nullable=True, index=True
    )

    role: Mapped[str] = mapped_column(String(64), index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(60), nullable=True)
    description: Mapped[str] = mapped_column(String(140), nullable=True)
    username: Mapped[str] = mapped_column(String(64), index=True)
    email_confirmed: Mapped[bool] = mapped_column(default=False)
    banned: Mapped[bool] = mapped_column(default=False)

    activation_token: Mapped[str] = mapped_column(String(64), nullable=True)
    activation_expire: Mapped[datetime] = mapped_column(nullable=True)

    # Field for email change flow
    new_email: Mapped[str] = mapped_column(
        String(255), index=True, nullable=True
    )

    password_reset_token: Mapped[str] = mapped_column(String(64), nullable=True)
    password_reset_expire: Mapped[datetime] = mapped_column(nullable=True)

    last_username_change: Mapped[datetime] = mapped_column(nullable=True)
    last_email_change: Mapped[datetime] = mapped_column(nullable=True)

    ignored_notifications: Mapped[list] = mapped_column(JSONB, default=list)
    updated: Mapped[datetime] = mapped_column(nullable=True)
    last_active: Mapped[datetime]
    created: Mapped[datetime]
    login: Mapped[datetime]

    is_followed: Mapped[bool] = query_expression(expire_on_flush=False)

    forbidden_actions: Mapped[list[str]] = mapped_column(
        JSONB, server_default="[]"
    )

    # Markers for frontend
    flags: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")

    email_messages: Mapped[list["EmailMessage"]] = relationship(
        back_populates="user",
    )

    auth_tokens: Mapped[list["AuthToken"]] = relationship(
        back_populates="user",
    )

    followers: Mapped[list["Follow"]] = relationship(
        foreign_keys="[Follow.followed_user_id]",
        back_populates="followed_user",
    )

    following: Mapped[list["Follow"]] = relationship(
        foreign_keys="[Follow.user_id]", back_populates="user"
    )

    watch: Mapped[list["AnimeWatch"]] = relationship(
        foreign_keys="[AnimeWatch.user_id]", back_populates="user"
    )

    read: Mapped[list["Read"]] = relationship(
        foreign_keys="[Read.user_id]", back_populates="user"
    )

    oauth_providers: Mapped[list["UserOAuth"]] = relationship(
        foreign_keys="[UserOAuth.user_id]", back_populates="user"
    )

    edits: Mapped[list["Edit"]] = relationship(
        foreign_keys="[Edit.author_id]", back_populates="author"
    )

    decisions: Mapped[list["Edit"]] = relationship(
        foreign_keys="[Edit.moderator_id]", back_populates="moderator"
    )

    avatar_image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
        index=True,
    )

    cover_image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
        index=True,
    )

    avatar_image: Mapped["Image"] = relationship(
        foreign_keys=[avatar_image_id], lazy="joined"
    )

    cover_image: Mapped["Image"] = relationship(
        foreign_keys=[cover_image_id], lazy="joined"
    )

    # Here we record users watch/read stats to prevent slow db queries
    # NOTE: if we add/remove fields from watch/read we must reflect them here
    anime_stats: Mapped[dict] = mapped_column(
        JSONB,
        default={
            "duration": 0,
            "completed": 0,
            "watching": 0,
            "planned": 0,
            "on_hold": 0,
            "dropped": 0,
        },
    )

    manga_stats: Mapped[dict] = mapped_column(
        JSONB,
        default={
            "completed": 0,
            "reading": 0,
            "planned": 0,
            "on_hold": 0,
            "dropped": 0,
        },
    )

    novel_stats: Mapped[dict] = mapped_column(
        JSONB,
        default={
            "completed": 0,
            "reading": 0,
            "planned": 0,
            "on_hold": 0,
            "dropped": 0,
        },
    )

    styles: Mapped[dict] = mapped_column(
        JSONB,
        default={
            "radius": None,
        },
    )

    preferences: Mapped[dict] = mapped_column(
        JSONB,
        default={
            "title_language": None,
            "name_language": None,
            "effects": None,
        },
    )

    links: Mapped[list] = mapped_column(JSONB, default=list)

    __table_args__ = (
        Index("ix_lower_username", func.lower(username), unique=True),
        Index("ix_lower_email", func.lower(email), unique=True),
        Index(
            "ix_users_search_update",
            "id",
            postgresql_where=text("needs_search_update"),
        ),
    )

    @hybrid_property
    def avatar(self):
        if (
            not self.avatar_image
            or self.avatar_image.ignore
            or not self.avatar_image.uploaded
            or self.role == "deleted"
        ):
            return "https://cdn.hikka.io/avatar.jpg"

        return self.avatar_image.url

    @hybrid_property
    def cover(self):
        if (
            not self.cover_image
            or self.cover_image.ignore
            or not self.cover_image.uploaded
            or self.role == "deleted"
        ):
            return None

        return self.cover_image.url

    @hybrid_property
    def active(self):
        now = datetime.now(UTC).replace(tzinfo=None)
        return self.last_active + timedelta(minutes=10) > now
