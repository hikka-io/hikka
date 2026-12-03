from app.edit.schemas import CharacterDetailContentEnum
from app.edit.schemas import CharacterDetailValueArgs
from app.common.schemas.anime import AnimeResponseWithWatch
from app.edit.schemas import CharacterDetailArgs
from app.common.schemas.manga import MangaResponseWithRead
from app.common.schemas.novel import NovelResponseWithRead
from app.common.schemas.character import CharacterResponse
from app.common.schemas.person import PersonResponse
from app.common.schemas import MediaTypeEnum
from pydantic import Field
from typing import Any

from app.schemas import (
    PaginationResponse,
    CustomModel,
)


# Responses
class CharacterFullResponse(CharacterResponse):
    description_ua: str | None = Field(examples=["..."])


class CharacterInfoMediaResponse(CustomModel):
    type: MediaTypeEnum
    spoiler: bool
    title: str
    url: str


class CharacterInfoExternalResponse(CustomModel):
    text: str
    url: str


class CharacterInfoRelationResponse(CustomModel):
    character: CharacterResponse
    character_role: str
    related_role: str
    spoiler: bool
    derived: bool


class CharacterInfoAppearanceResponse(CustomModel):
    appearance_note: str | None
    title_original: str | None
    title_ua: str | None
    title_en: str | None
    data_type: str
    image: str | None
    slug: str


class CharacterInfoDetailContentResponse(CustomModel):
    content_type: CharacterDetailContentEnum
    title_original: str | None
    title_ua: str | None
    title_en: str | None
    slug: str


class CharacterInfoDetailValueResponse(CharacterDetailValueArgs):
    content: CharacterInfoDetailContentResponse | None = None


class CharacterInfoDetailResponse(CharacterDetailArgs):
    content: CharacterInfoDetailContentResponse | None = None
    # Links to the context of the character detail, such as age in the particular season
    extra_values: list[CharacterInfoDetailValueResponse] = []


class CharacterInfoVoiceResponse(CustomModel):
    person: PersonResponse
    language: str


class CharacterInfoResponse(CharacterFullResponse, CustomModel):
    # Image uploaded by users and the image from MyAnimeList
    original_image: str | None
    custom_image: str | None
    comments_count: int
    voices_count: int
    anime_count: int
    manga_count: int
    novel_count: int
    voice_actors: list[CharacterInfoVoiceResponse]
    relations: list[CharacterInfoRelationResponse]
    article: list[dict[str, Any]] | None
    first_anime_appearance: CharacterInfoAppearanceResponse | None
    first_manga_appearance: CharacterInfoAppearanceResponse | None
    first_novel_appearance: CharacterInfoAppearanceResponse | None
    media: list[CharacterInfoMediaResponse]
    spoiler_names: list[str]
    details: list[CharacterInfoDetailResponse]
    external: list[CharacterInfoExternalResponse]


class CharacterVoiceResponse(CustomModel):
    anime: AnimeResponseWithWatch
    person: PersonResponse
    language: str


class CharacterAnimeResponse(CustomModel):
    main: bool = Field(examples=[True])
    anime: AnimeResponseWithWatch


class CharacterMangaResponse(CustomModel):
    main: bool = Field(examples=[True])
    manga: MangaResponseWithRead


class CharacterNovelResponse(CustomModel):
    main: bool = Field(examples=[True])
    novel: NovelResponseWithRead


class CharactersSearchPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[CharacterResponse]


class CharacterAnimePaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[CharacterAnimeResponse]


class CharacterMangaPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[CharacterMangaResponse]


class CharacterNovelPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[CharacterNovelResponse]


class CharacterVoicesPaginationResponse(CustomModel):
    list: list[CharacterVoiceResponse]
    pagination: PaginationResponse
