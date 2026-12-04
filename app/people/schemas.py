from app.common.schemas.anime import AnimeResponseWithWatch
from app.common.schemas.manga import MangaResponseWithRead
from app.common.schemas.novel import NovelResponseWithRead
from app.common.schemas.character import CharacterResponse
from app.common.schemas.person import PersonResponse

from app.schemas import (
    PaginationResponse,
    CustomModel,
)


# Responses
class PersonCountResponse(PersonResponse, CustomModel):
    characters_count: int
    favourites_count: int
    comments_count: int
    anime_count: int
    manga_count: int
    novel_count: int


class RoleResponse(CustomModel):
    name_en: str | None
    name_ua: str | None


class PersonAnimeResponse(CustomModel):
    roles: list[RoleResponse]
    anime: AnimeResponseWithWatch


class PersonMangaResponse(CustomModel):
    roles: list[RoleResponse]
    manga: MangaResponseWithRead


class PersonNovelResponse(CustomModel):
    roles: list[RoleResponse]
    novel: NovelResponseWithRead


class PersonCharactersResponse(CustomModel):
    character: CharacterResponse
    anime: AnimeResponseWithWatch
    language: str


class PersonSearchPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[PersonResponse]


class PersonAnimePaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[PersonAnimeResponse]


class PersonMangaPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[PersonMangaResponse]


class PersonNovelPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[PersonNovelResponse]


class PersonCharactersPaginationResponse(CustomModel):
    pagination: PaginationResponse
    list: list[PersonCharactersResponse]
