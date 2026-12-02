from sqlalchemy import UniqueConstraint, CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB
from ..base import Base


# Temporary copy of the character sheet with changes proposed in pending edit
# It is removed as soon as edit gets accepted, denied or closed
class CharacterDraft(Base):
    __tablename__ = "service_character_drafts"

    # Simple fields of the sheet with changes made by the author
    fields: Mapped[dict] = mapped_column(JSONB, default={})

    # Simple fields, media and relations author has started from
    base: Mapped[dict] = mapped_column(JSONB, default={})

    edit_id = mapped_column(
        ForeignKey("service_edits.edit_id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )

    edit: Mapped["CharacterEdit"] = relationship(
        back_populates="draft", foreign_keys=[edit_id]
    )

    media: Mapped[list["CharacterDraftMedia"]] = relationship(
        order_by="CharacterDraftMedia.position",
        cascade="all, delete-orphan",
        back_populates="draft",
        lazy="selectin",
    )

    relations: Mapped[list["CharacterDraftRelation"]] = relationship(
        order_by="CharacterDraftRelation.position",
        cascade="all, delete-orphan",
        back_populates="draft",
        lazy="selectin",
    )

    blocks: Mapped[list["CharacterDraftBlock"]] = relationship(
        order_by="CharacterDraftBlock.position",
        cascade="all, delete-orphan",
        back_populates="draft",
        lazy="selectin",
    )


class CharacterDraftMedia(Base):
    __tablename__ = "service_character_draft_media"
    __table_args__ = (
        UniqueConstraint("draft_id", "external_url"),
        UniqueConstraint("draft_id", "image_id"),
        CheckConstraint(
            "(image_id IS NULL) != (external_url IS NULL)",
            name="service_character_draft_media_source_check",
        ),
    )

    title: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(16))
    spoiler: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)

    draft_id = mapped_column(
        ForeignKey("service_character_drafts.id", ondelete="CASCADE"),
        index=True,
    )

    # Link to the external media, it's empty for uploaded images
    external_url: Mapped[str] = mapped_column(String(255), nullable=True)

    # It's empty for external media
    image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="CASCADE"),
        index=True,
    )

    draft: Mapped["CharacterDraft"] = relationship(
        back_populates="media", foreign_keys=[draft_id]
    )

    image: Mapped["Image"] = relationship(
        foreign_keys=[image_id], lazy="joined"
    )

    @property
    def url(self):
        if self.external_url is not None:
            return self.external_url

        return self.image.url


class CharacterDraftRelation(Base):
    __tablename__ = "service_character_draft_relations"
    __table_args__ = (
        UniqueConstraint("draft_id", "related_id", "related_role"),
    )

    character_role: Mapped[str] = mapped_column(String(255))
    related_role: Mapped[str] = mapped_column(String(255))
    spoiler: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)

    draft_id = mapped_column(
        ForeignKey("service_character_drafts.id", ondelete="CASCADE"),
        index=True,
    )

    related_id = mapped_column(
        ForeignKey("service_content_characters.id", ondelete="CASCADE"),
        index=True,
    )

    draft: Mapped["CharacterDraft"] = relationship(
        back_populates="relations", foreign_keys=[draft_id]
    )

    related: Mapped["Character"] = relationship(
        foreign_keys=[related_id], lazy="joined"
    )


# One block of the description: paragraph, list, table, image group, etc.
# Base block is empty for added blocks and block is empty for removed ones
class CharacterDraftBlock(Base):
    __tablename__ = "service_character_draft_blocks"

    status: Mapped[str] = mapped_column(String(16))
    position: Mapped[int] = mapped_column(default=0)

    base_block: Mapped[dict] = mapped_column(
        JSONB(none_as_null=True), nullable=True
    )

    block: Mapped[dict] = mapped_column(
        JSONB(none_as_null=True), nullable=True
    )

    draft_id = mapped_column(
        ForeignKey("service_character_drafts.id", ondelete="CASCADE"),
        index=True,
    )

    draft: Mapped["CharacterDraft"] = relationship(
        back_populates="blocks", foreign_keys=[draft_id]
    )
