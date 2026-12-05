from app.common.schemas.manga import MangaResponse, MangaMediaEnum
from app.common.schemas.novel import NovelResponse, NovelMediaEnum
from app.common.schemas.search import ReadSearchBaseMixin
from app.common.schemas.read import ReadResponseBase
from app.utils import check_score_range, check_sort
from app.common.schemas.read import ReadStatusEnum
from app.common.schemas.user import UserResponse
from pydantic import Field, field_validator
from app.schemas import PaginationResponse
from app.common.fields import ListDate
from pydantic import model_validator
from app import constants
from enum import Enum

from app.schemas import (
    CustomModel,
    YearsMixin,
)


# Enums
class ReadContentTypeEnum(str, Enum):
    content_manga = constants.CONTENT_MANGA
    content_novel = constants.CONTENT_NOVEL


# Args
class ReadArgs(CustomModel):
    note: str | None = Field(default=None, max_length=2048, examples=["🤯"])
    chapters: int = Field(default=0, ge=0, le=10000, examples=[3])
    volumes: int = Field(default=0, ge=0, le=10000, examples=[3])
    rereads: int = Field(default=0, ge=0, le=100, examples=[2])
    score: int = Field(default=0, ge=0, le=10, examples=[8])
    start_date: ListDate | None = None
    end_date: ListDate | None = None
    status: ReadStatusEnum

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date is not None and self.end_date is not None:
            if self.start_date > self.end_date:
                raise ValueError("Hello there time traveler")

        return self


class ReadSearchArgs(CustomModel, ReadSearchBaseMixin, YearsMixin):
    media_type: list[MangaMediaEnum | NovelMediaEnum] = []
    sort: list[str] = ["read_score:desc", "read_created:desc"]
    read_status: ReadStatusEnum | None = None

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "native_score",
                "native_scored_by",
                "read_chapters",
                "read_volumes",
                "read_updated",
                "read_created",
                "read_score",
                "favourited_by",
                "media_type",
                "start_date",
                "scored_by",
                "score",
            ],
        )

    @field_validator("score", "native_score")
    def validate_score(cls, scores):
        return check_score_range(scores)


# Responses
class ReadResponse(ReadResponseBase):
    content: MangaResponse | NovelResponse


class UserResponseWithRead(UserResponse):
    read: list[ReadResponseBase]


class UserReadPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[UserResponseWithRead]


class ReadStatsResponse(CustomModel):
    completed: int = Field(examples=[20])
    reading: int = Field(examples=[3])
    planned: int = Field(examples=[7])
    dropped: int = Field(examples=[1])
    on_hold: int = Field(examples=[2])


class ReadPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[ReadResponse]
