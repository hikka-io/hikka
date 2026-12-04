from app.common.schemas.person import ContentAuthorResponse
from app.common.schemas.manga import MangaResponseWithRead
from app.common.schemas.review import ReviewStatsResponse
from app.common.schemas.magazine import MagazineResponse
from app.common.schemas.read import ReadStatsResponse
from app.common.schemas.genre import GenreResponse
from pydantic import field_validator
from app.schemas import datetime_pd
from typing import Literal
from app import constants

from app.schemas import (
    PaginationResponse,
    ExternalResponse,
    CustomModel,
)


# Responses
class MangaPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[MangaResponseWithRead]


class MangaInfoResponse(CustomModel):
    data_type: Literal["manga"]
    review_stats: ReviewStatsResponse
    authors: list[ContentAuthorResponse]
    magazines: list[MagazineResponse]
    external: list[ExternalResponse]
    start_date: datetime_pd | None
    end_date: datetime_pd | None
    created: datetime_pd | None
    updated: datetime_pd | None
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
    synonyms: list[str]
    favourites_count: int
    comments_count: int
    has_franchise: bool
    translated_ua: bool
    native_score: float
    volumes: int | None
    status: str | None
    image: str | None
    year: int | None
    scored_by: int
    score: float
    mal_id: int
    nsfw: bool
    slug: str

    @field_validator("external")
    def external_ordering(cls, value):
        def read_sort(item):
            order = {"DGManga": 0}
            return order.get(item.text, 2)

        def reorder_read(input_list):
            return sorted(input_list, key=read_sort)

        general = []
        read = []

        for entry in value:
            if entry.type == constants.EXTERNAL_GENERAL:
                general.append(entry)

            if entry.type == constants.EXTERNAL_READ:
                read.append(entry)

        return general + reorder_read(read)
