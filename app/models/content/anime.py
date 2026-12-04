from ..association import genres_anime_association_table
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import query_expression
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import mapped_column
from sqlalchemy.orm import relationship
from sqlalchemy.orm import Mapped
from datetime import datetime
from sqlalchemy import Index
from sqlalchemy import text
from ..base import Base

from ..mixins import (
    NeedsSearchUpdateMixin,
    FavouriteContentMixin,
    CommentContentMixin,
    IgnoredFieldsMixin,
    ReviewStatsMixin,
    NativeScoreMixin,
    SynonymsMixin,
    ContentMixin,
    UpdatedMixin,
    DeletedMixin,
    SlugMixin,
)


class Anime(
    Base,
    SlugMixin,
    ContentMixin,
    UpdatedMixin,
    DeletedMixin,
    SynonymsMixin,
    NativeScoreMixin,
    ReviewStatsMixin,
    IgnoredFieldsMixin,
    CommentContentMixin,
    FavouriteContentMixin,
    NeedsSearchUpdateMixin,
):
    __tablename__ = "service_content_anime"

    __table_args__ = (
        Index(
            "ix_anime_search_update",
            "content_id",
            postgresql_where=text("needs_search_update"),
        ),
    )

    favourite_created: Mapped[datetime] = query_expression()

    # Multilang fields
    title_native: Mapped[str] = mapped_column(String(255), nullable=True)
    title_ja: Mapped[str] = mapped_column(String(255), nullable=True)
    title_en: Mapped[str] = mapped_column(String(255), nullable=True)
    title_ua: Mapped[str] = mapped_column(String(255), nullable=True)
    synopsis_en: Mapped[str] = mapped_column(nullable=True)
    synopsis_ua: Mapped[str] = mapped_column(nullable=True)

    # Service fields
    aggregator_updated: Mapped[datetime] = mapped_column(nullable=True)
    airing_seasons: Mapped[list] = mapped_column(JSONB, default=list)
    mal_id: Mapped[int] = mapped_column(index=True, nullable=True)
    translated_ua: Mapped[bool] = mapped_column(default=False)
    needs_update: Mapped[bool] = mapped_column(default=False)
    created: Mapped[datetime] = mapped_column(nullable=True)

    # Metadata
    rating: Mapped[str] = mapped_column(String(16), index=True, nullable=True)
    source: Mapped[str] = mapped_column(String(16), index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(16), index=True, nullable=True)
    season: Mapped[str] = mapped_column(String(6), index=True, nullable=True)
    episodes_released: Mapped[int] = mapped_column(nullable=True)
    year: Mapped[int] = mapped_column(index=True, nullable=True)
    start_date: Mapped[datetime] = mapped_column(nullable=True)
    episodes_total: Mapped[int] = mapped_column(nullable=True)
    end_date: Mapped[datetime] = mapped_column(nullable=True)
    duration: Mapped[int] = mapped_column(nullable=True)
    nsfw: Mapped[bool] = mapped_column(nullable=True)
    scored_by: Mapped[int] = mapped_column(default=0)
    score: Mapped[float] = mapped_column(default=0)
    media_type: Mapped[str] = mapped_column(
        String(16), index=True, nullable=True
    )

    schedule: Mapped[list] = mapped_column(JSONB, default=list)
    external: Mapped[list] = mapped_column(JSONB, default=list)
    videos: Mapped[list] = mapped_column(JSONB, default=list)
    stats: Mapped[dict] = mapped_column(JSONB, default=dict)
    ost: Mapped[list] = mapped_column(JSONB, default=list)

    voices: Mapped[list["AnimeVoice"]] = relationship(
        back_populates="anime", viewonly=True
    )

    staff: Mapped[list["AnimeStaff"]] = relationship(
        back_populates="anime", viewonly=True
    )

    episodes_list: Mapped[list["AnimeEpisode"]] = relationship(
        back_populates="anime", viewonly=True
    )

    characters: Mapped[list["AnimeCharacter"]] = relationship(
        back_populates="anime", viewonly=True
    )

    recommendations: Mapped[list["AnimeRecommendation"]] = relationship(
        foreign_keys="[AnimeRecommendation.anime_id]",
        back_populates="anime",
        viewonly=True,
    )

    genres: Mapped[list["Genre"]] = relationship(
        secondary=genres_anime_association_table,
        back_populates="anime",
        # Solution to not write selectinload for each AnimeResponse
        lazy="selectin",
    )

    companies: Mapped[list["CompanyAnime"]] = relationship(
        back_populates="anime", viewonly=True
    )

    watch: Mapped[list["AnimeWatch"]] = relationship(
        foreign_keys="[AnimeWatch.anime_id]",
        back_populates="anime",
    )

    image_id = mapped_column(
        ForeignKey("service_images.id", ondelete="SET NULL"), index=True
    )

    image_relation: Mapped["Image"] = relationship(lazy="joined")

    franchise_id = mapped_column(
        ForeignKey("service_content_franchises.id", ondelete="SET NULL"),
        index=True,
    )

    franchise_relation: Mapped["Franchise"] = relationship(
        back_populates="anime", foreign_keys=[franchise_id]
    )

    # TODO: Check AssociationProxy
    # https://docs.sqlalchemy.org/en/20/orm/extensions/associationproxy.html
    producers: Mapped[list["Company"]] = relationship(
        secondary="service_content_companies_anime",
        # primaryjoin="Anime.id == CompanyAnime.anime_id",
        primaryjoin=(
            "and_("
            "Anime.id == CompanyAnime.anime_id,"
            "Anime.deleted == false())"  # Magic, do not touch
        ),
        secondaryjoin=(
            "and_("
            "CompanyAnime.company_id == Company.id,"
            "CompanyAnime.type == 'producer')"
        ),
        viewonly=True,
    )

    studios: Mapped[list["Company"]] = relationship(
        secondary="service_content_companies_anime",
        # primaryjoin="Anime.id == CompanyAnime.anime_id",
        primaryjoin=(
            "and_("
            "Anime.id == CompanyAnime.anime_id,"
            "Anime.deleted == false())"  # Magic, do not touch
        ),
        secondaryjoin=(
            "and_("
            "CompanyAnime.company_id == Company.id,"
            "CompanyAnime.type == 'studio')"
        ),
        viewonly=True,
        # Same as with genres above
        lazy="selectin",
    )

    # Very dirty hacks, but they do the trick
    @hybrid_property
    def image(self):
        if not self.image_relation:
            return None

        if self.image_relation.ignore or not self.image_relation.uploaded:
            return None

        return self.image_relation.url

    @hybrid_property
    def has_franchise(self):
        return self.franchise_id is not None

    @hybrid_property
    def data_type(self):
        return "anime"
