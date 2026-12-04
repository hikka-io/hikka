from app.common.schemas.person import ContentAuthorResponse
from app.common.schemas.novel import NovelResponseWithRead
from app.common.schemas.review import ReviewStatsResponse
from app.common.schemas.magazine import MagazineResponse
from app.common.schemas.read import ReadStatsResponse
from app.common.schemas.genre import GenreResponse
from app.schemas import datetime_pd
from typing import Literal

from app.schemas import (
    PaginationResponse,
    ExternalResponse,
    CustomModel,
)


# Responses
class NovelPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[NovelResponseWithRead]


class NovelInfoResponse(CustomModel):
    data_type: Literal["novel"]
    review_stats: ReviewStatsResponse
    authors: list[ContentAuthorResponse]
    magazines: list[MagazineResponse]
    external: list[ExternalResponse]
    start_date: datetime_pd | None
    end_date: datetime_pd | None
    genres: list[GenreResponse]
    title_original: str | None
    title_native: str | None
    stats: ReadStatsResponse
    synopsis_en: str | None
    synopsis_ua: str | None
    media_type: str | None
    native_scored_by: int
    chapters: int | None
    title_en: str | None
    title_ua: str | None
    updated: datetime_pd
    synonyms: list[str]
    favourites_count: int
    comments_count: int
    has_franchise: bool
    translated_ua: bool
    volumes: int | None
    native_score: float
    status: str | None
    image: str | None
    year: int | None
    scored_by: int
    score: float
    mal_id: int
    nsfw: bool
    slug: str
