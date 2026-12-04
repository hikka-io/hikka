from app.utils import is_empty_markdown, is_valid_tag, check_sort
from app.schemas import PaginationResponse, CustomModel
from pydantic import Field, field_validator
from typing import Annotated

from app.common.schemas.collection import (
    CollectionContentTypeEnum,
    CollectionVisibilityEnum,
    CollectionResponse,
)


# Args
class CollectionContentArgs(CustomModel):
    comment: str | None = Field(default=None, min_length=3, max_length=2048)
    label: str | None = Field(default=None, min_length=1, max_length=2048)
    order: int = Field(ge=1, le=500)
    slug: str


class CollectionContentAddArgs(CustomModel):
    comment: str | None = Field(default=None, min_length=3, max_length=2048)
    label: str | None = Field(default=None, min_length=1, max_length=2048)


class UserCollectionsArgs(CustomModel):
    content_type: CollectionContentTypeEnum
    content: str | None = None
    query: str | None = Field(default=None, min_length=2, max_length=255)


class CollectionsListArgs(CustomModel):
    sort: list[str] = ["system_ranking:desc", "created:desc"]
    content: list[str] = Field([], max_length=1)
    content_type: CollectionContentTypeEnum | None = None
    author: str | None = None
    only_public: bool = True
    tags: list[str] = Field([], max_length=3)

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "system_ranking",
                "created",
            ],
        )


class CollectionArgs(CustomModel):
    description: str = Field(min_length=3, max_length=65536)
    title: str = Field(min_length=3, max_length=255)
    tags: list[str] = Field(max_length=3)
    visibility: CollectionVisibilityEnum
    content: list[CollectionContentArgs]
    content_type: CollectionContentTypeEnum
    labels_order: list[Annotated[str, Field(max_length=2048)]] = Field(
        max_length=500
    )
    spoiler: bool
    nsfw: bool

    @field_validator("tags")
    def validate_tags(cls, tags):
        if not all(is_valid_tag(tag) for tag in tags):
            raise ValueError("Invalid tag")

        return tags

    @field_validator("labels_order")
    def validate_labels_order(cls, labels_order):
        if len(set(labels_order)) != len(labels_order):
            raise ValueError("Label order duplicates")

        return labels_order

    @field_validator("description")
    def validate_description(cls, description):
        description = description.strip("\n")

        if is_empty_markdown(description):
            raise ValueError("Field description consists of empty markdown")

        return description


# Responses
class CollectionsListResponse(CustomModel):
    pagination: PaginationResponse
    list: list[CollectionResponse]


class CollectionInfoResponse(CollectionResponse):
    favourites_count: int


class UserCollectionResponse(CustomModel):
    content_type: CollectionContentTypeEnum
    visibility: CollectionVisibilityEnum
    content_label: str | None
    labels_order: list[str]
    has_content: bool
    image: str | None
    reference: str
    spoiler: bool
    entries: int
    title: str
    nsfw: bool


class UserCollectionsListResponse(CustomModel):
    pagination: PaginationResponse
    list: list[UserCollectionResponse]
