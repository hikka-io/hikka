from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from ..base import Base

from sqlalchemy.orm import (
    query_expression,
    mapped_column,
    relationship,
    Mapped,
)

from sqlalchemy import (
    UniqueConstraint,
    CheckConstraint,
    ForeignKey,
    String,
    Index,
    text,
)

from ..mixins import (
    NeedsSearchUpdateMixin,
    CommentContentMixin,
    FavoritesMixin,
    SynonymsMixin,
    ContentMixin,
    UpdatedMixin,
    NamesMixin,
    SlugMixin,
)


def get_image_url(image):
    """Url of the image, if it can be shown"""

    if not image:
        return None

    if image.ignore or not image.uploaded:
        return None

    return image.url


class Character(
    Base,
    SlugMixin,
    NamesMixin,
    ContentMixin,
    UpdatedMixin,
    SynonymsMixin,
    FavoritesMixin,
    CommentContentMixin,
    NeedsSearchUpdateMixin,
):
    __tablename__ = "service_content_characters"

    __table_args__ = (
        Index(
            "ix_characters_search_update",
            "content_id",
            postgresql_where=text("needs_search_update"),
        ),
    )

    needs_count_update: Mapped[bool] = mapped_column(default=True)
    voices_count: Mapped[int] = mapped_column(default=0)
    anime_count: Mapped[int] = mapped_column(default=0)
    manga_count: Mapped[int] = mapped_column(default=0)
    novel_count: Mapped[int] = mapped_column(default=0)

    favourite_created: Mapped[datetime] = query_expression()

    # Fallback description format: plain text with the markdown notation 
    description_ua: Mapped[str] = mapped_column(nullable=True)

    # Rich-text document, main source of the character description
    article: Mapped[list] = mapped_column(
        JSONB(none_as_null=True), nullable=True
    )

    spoiler_names: Mapped[list] = mapped_column(
        JSONB, default=[], server_default="[]"
    )

    # List of freeform key-value pairs: age, height, gender, etc.
    details: Mapped[list] = mapped_column(
        JSONB, default=[], server_default="[]"
    )

    # Unordered list of links to other sites: wiki, forum, etc.
    external: Mapped[list] = mapped_column(
        JSONB, default=[], server_default="[]"
    )

    orphan: Mapped[bool] = mapped_column(default=False)

    first_anime_appearance_id = mapped_column(
        ForeignKey("service_content_anime.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    first_manga_appearance_id = mapped_column(
        ForeignKey("service_content_manga.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    first_novel_appearance_id = mapped_column(
        ForeignKey("service_content_novel.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Where exactly character appears: number or name of episode, chapter, etc.
    first_anime_appearance_note: Mapped[str] = mapped_column(nullable=True)
    first_manga_appearance_note: Mapped[str] = mapped_column(nullable=True)
    first_novel_appearance_note: Mapped[str] = mapped_column(nullable=True)

    first_anime_appearance: Mapped["Anime"] = relationship(
        foreign_keys=[first_anime_appearance_id]
    )

    first_manga_appearance: Mapped["Manga"] = relationship(
        foreign_keys=[first_manga_appearance_id]
    )

    first_novel_appearance: Mapped["Novel"] = relationship(
        foreign_keys=[first_novel_appearance_id]
    )

    image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="SET NULL"), index=True
    )

    # Original image from MyAnimeList, updated by the aggregator
    image_relation: Mapped["Image"] = relationship(
        foreign_keys=[image_id], lazy="joined"
    )

    # Image uploaded by users, shown instead of the original one
    custom_image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="SET NULL"), index=True
    )

    custom_image_relation: Mapped["Image"] = relationship(
        foreign_keys=[custom_image_id], lazy="joined"
    )

    media: Mapped[list["CharacterMedia"]] = relationship(
        order_by="CharacterMedia.position",
        cascade="all, delete-orphan",
        back_populates="character",
    )

    relations: Mapped[list["CharacterRelation"]] = relationship(
        foreign_keys="CharacterRelation.character_id",
        cascade="all, delete-orphan",
        back_populates="character",
    )

    anime: Mapped[list["AnimeCharacter"]] = relationship(
        back_populates="character", viewonly=True
    )

    manga: Mapped[list["MangaCharacter"]] = relationship(
        back_populates="character", viewonly=True
    )

    novel: Mapped[list["NovelCharacter"]] = relationship(
        back_populates="character", viewonly=True
    )

    voices: Mapped[list["AnimeVoice"]] = relationship(
        back_populates="character", viewonly=True
    )

    @hybrid_property
    def image(self):
        if self.custom_image is not None:
            return self.custom_image

        return self.original_image

    @hybrid_property
    def custom_image(self):
        return get_image_url(self.custom_image_relation)

    @hybrid_property
    def original_image(self):
        return get_image_url(self.image_relation)

    @hybrid_property
    def data_type(self):
        return "character"


class AnimeCharacter(Base):
    __tablename__ = "service_content_anime_characters"

    main: Mapped[bool]

    character_id = mapped_column(
        ForeignKey("service_content_characters.id"),
        index=True,
    )

    anime_id = mapped_column(
        ForeignKey("service_content_anime.id"),
        index=True,
    )

    character: Mapped["Character"] = relationship(
        back_populates="anime", foreign_keys=[character_id]
    )

    anime: Mapped["Anime"] = relationship(
        back_populates="characters", foreign_keys=[anime_id]
    )

    unique_constraint = UniqueConstraint(character_id, anime_id)


class MangaCharacter(Base):
    __tablename__ = "service_content_manga_characters"

    main: Mapped[bool]

    character_id = mapped_column(
        ForeignKey("service_content_characters.id"),
        index=True,
    )

    manga_id = mapped_column(
        ForeignKey("service_content_manga.id"),
        index=True,
    )

    character: Mapped["Character"] = relationship(
        back_populates="manga", foreign_keys=[character_id]
    )

    manga: Mapped["Manga"] = relationship(
        back_populates="characters", foreign_keys=[manga_id]
    )

    unique_constraint = UniqueConstraint(character_id, manga_id)


class NovelCharacter(Base):
    __tablename__ = "service_content_novel_characters"

    main: Mapped[bool]

    character_id = mapped_column(
        ForeignKey("service_content_characters.id"),
        index=True,
    )

    novel_id = mapped_column(
        ForeignKey("service_content_novel.id"),
        index=True,
    )

    character: Mapped["Character"] = relationship(
        back_populates="novel", foreign_keys=[character_id]
    )

    novel: Mapped["Novel"] = relationship(
        back_populates="characters", foreign_keys=[novel_id]
    )

    unique_constraint = UniqueConstraint(character_id, novel_id)


class CharacterMedia(Base):
    __tablename__ = "service_content_character_media"
    __table_args__ = (
        UniqueConstraint("character_id", "external_url"),
        CheckConstraint(
            "(image_id IS NULL) != (external_url IS NULL)",
            name="service_content_character_media_source_check",
        ),
    )

    title: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(16))
    spoiler: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)

    character_id = mapped_column(
        ForeignKey("service_content_characters.id", ondelete="CASCADE"),
        index=True,
    )

    # Link to the external media, it's empty for uploaded images
    external_url: Mapped[str] = mapped_column(String(255), nullable=True)

    # It's empty for external media
    image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )

    character: Mapped["Character"] = relationship(
        back_populates="media", foreign_keys=[character_id]
    )

    image: Mapped["Image"] = relationship(
        foreign_keys=[image_id], lazy="joined"
    )

    @property
    def url(self):
        if self.external_url is not None:
            return self.external_url

        return self.image.url


class CharacterRelation(Base):
    __tablename__ = "service_content_character_relations"
    __table_args__ = (
        UniqueConstraint("character_id", "related_id", "related_role"),
    )

    # Who is related character to this one and the other way around
    character_role: Mapped[str] = mapped_column(String(255))
    related_role: Mapped[str] = mapped_column(String(255))
    spoiler: Mapped[bool] = mapped_column(default=False)
    position: Mapped[int] = mapped_column(default=0)

    character_id = mapped_column(
        ForeignKey("service_content_characters.id", ondelete="CASCADE"),
        index=True,
    )

    related_id = mapped_column(
        ForeignKey("service_content_characters.id", ondelete="CASCADE"),
        index=True,
    )

    character: Mapped["Character"] = relationship(
        back_populates="relations", foreign_keys=[character_id]
    )

    related: Mapped["Character"] = relationship(foreign_keys=[related_id])
