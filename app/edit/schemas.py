from app.common.schemas.manga import MangaResponse, MangaMediaEnum
from app.common.schemas.novel import NovelResponse, NovelMediaEnum
from app.common.schemas.character import CharacterResponse
from app.common.schemas.person import PersonResponse
from app.common.schemas.user import UserResponse
from app.common.schemas import Document
from app.schemas import datetime_pd
from app.utils import check_sort
from typing import Annotated
from app import constants
from enum import Enum

from app.common.schemas.anime import (
    AnimeAgeRatingEnum,
    AnimeMediaEnum,
    AnimeResponse,
)

from pydantic import (
    model_serializer,
    model_validator,
    BeforeValidator,
    ValidationError,
    field_validator,
    HttpUrl,
    Field,
)

from app.common.utils import (
    calculate_document_length,
    find_document_videos,
    check_url_length,
    get_youtube_url,
    get_media_type,
    get_youtube_id,
    get_sheet_urls,
)

from app.schemas import (
    CustomModelExtraIgnore,
    PaginationResponse,
    ContentStatusEnum,
    QuerySearchArgs,
    PaginationArgs,
    AnimeResponse,
    MangaResponse,
    NovelResponse,
    UserResponse,
    CustomModel
)


# Enums
class ContentToDoEnum(str, Enum):
    synopsis_ua = constants.TODO_SYNOPSIS_UA
    title_ua = constants.TODO_TITLE_UA


class EditContentToDoEnum(str, Enum):
    content_anime = constants.CONTENT_ANIME
    content_manga = constants.CONTENT_MANGA
    content_novel = constants.CONTENT_NOVEL


class EditContentTypeEnum(str, Enum):
    content_character = constants.CONTENT_CHARACTER
    content_person = constants.CONTENT_PERSON
    content_anime = constants.CONTENT_ANIME
    content_manga = constants.CONTENT_MANGA
    content_novel = constants.CONTENT_NOVEL


class EditStatusEnum(str, Enum):
    edit_accepted = constants.EDIT_ACCEPTED
    edit_pending = constants.EDIT_PENDING
    edit_denied = constants.EDIT_DENIED
    edit_closed = constants.EDIT_CLOSED


class CharacterDetailContentEnum(str, Enum):
    content_anime = constants.CONTENT_ANIME
    content_manga = constants.CONTENT_MANGA
    content_novel = constants.CONTENT_NOVEL


# Args
class EditSearchArgs(CustomModel):
    sort: list[str] = ["edit_id:desc", "created:desc"]
    content_type: EditContentTypeEnum | None = None
    status: EditStatusEnum | None = None
    moderator: str | None = None

    # TODO: remove once frontend moves to authors
    author: str | None = Field(None, json_schema_extra={"deprecated": True})

    authors: list[str] = Field([], max_length=10)
    slug: str | None = None

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "edit_id",
                "created",
            ],
        )


class EditArgs(CustomModel):
    description: str | None = Field(None, examples=["..."], max_length=2048)
    auto: bool = Field(default=False)
    base: dict | None = None
    after: dict

    @field_validator("after")
    def validate_after(cls, after):
        if after == {}:
            raise ValueError("After field can't be empty")

        return after

    @field_validator("description")
    def validate_description(cls, description):
        return description.strip("\n") if description else description


class AnimeEditArgs(CustomModel):
    synopsis_en: str | None = Field(None, examples=["..."])
    synopsis_ua: str | None = Field(None, examples=["..."])
    synonyms: list[str] | None = None

    title_ja: str | None = Field(
        None,
        examples=["Kimetsu no Yaiba: Mugen Ressha-hen"],
        max_length=255,
    )

    title_en: str | None = Field(
        None,
        examples=["Demon Slayer: Kimetsu no Yaiba Mugen Train Arc"],
        max_length=255,
    )

    title_ua: str | None = Field(
        None,
        examples=["Клинок, який знищує демонів: Арка Нескінченного потяга"],
        max_length=255,
    )


class MangaEditArgs(CustomModel):
    synopsis_en: str | None = Field(None, examples=["..."])
    synopsis_ua: str | None = Field(None, examples=["..."])
    synonyms: list[str] | None = None
    title_original: str | None = None
    title_en: str | None = None
    title_ua: str | None = None


class NovelEditArgs(CustomModel):
    synopsis_en: str | None = Field(None, examples=["..."])
    synopsis_ua: str | None = Field(None, examples=["..."])
    synonyms: list[str] | None = None
    title_original: str | None = None
    title_en: str | None = None
    title_ua: str | None = None


class PersonEditArgs(CustomModel):
    description_ua: str | None = Field(None, examples=["..."])
    name_native: str | None = Field(
        None, examples=["丸山 博雄"], max_length=255
    )
    name_ua: str | None = Field(None, examples=["Хіро Маруяма"], max_length=255)
    name_en: str | None = Field(
        None, examples=["Hiroo Maruyama"], max_length=255
    )
    synonyms: list[str] | None = None


# Character sheet
def strip_text(value):
    if isinstance(value, str):
        return value.strip()

    return value


# Text which can't consist of spaces only
NonEmptyText = Annotated[
    str, BeforeValidator(strip_text), Field(min_length=1, max_length=255)
]


def get_external_sort_key(entry) -> tuple[str, str]:
    return (entry.text.casefold(), str(entry.url))


def remove_empty(result: dict, fields: list[str]) -> dict:
    """Remove optional fields which are not filled in"""

    for field in fields:
        if not result.get(field):
            result.pop(field, None)

    return result


# Anime/Manga/Novel the value belongs to
class CharacterDetailContentArgs(CustomModel):
    content_type: CharacterDetailContentEnum
    slug: str = Field(min_length=1, max_length=255)


# Value may lead either to the Anime/Manga/Novel or to the external source (wiki)
class CharacterDetailLinkArgs(CustomModel):
    content: CharacterDetailContentArgs | None = None
    url: HttpUrl | None = None

    @field_validator("url")
    def validate_url(cls, url):
        return check_url_length(url)

    @model_validator(mode="after")
    def validate_link(self):
        if self.content is not None and self.url is not None:
            raise ValueError("Value can't have both title and link")

        return self


class CharacterDetailValueArgs(CharacterDetailLinkArgs):
    value: NonEmptyText

    # Only this value is hidden, for example an age after a time skip
    spoiler: bool = False

    # Values which are not spoilers look the same as the ones saved before
    # the spoiler field was added, otherwise they would be shown as changed
    @model_serializer(mode="wrap")
    def serialize_value(self, handler):
        return remove_empty(handler(self), ["content", "url", "spoiler"])

    def get_unique_key(self) -> tuple:
        """Value with its link, the spoiler doesn't make a value different"""

        content_key = None

        if self.content is not None:
            content_key = (self.content.content_type, self.content.slug)

        return (self.value, content_key, str(self.url))


class CharacterDetailArgs(CharacterDetailLinkArgs):
    value: NonEmptyText
    key: NonEmptyText
    spoiler: bool = False

    # The first value is stored in the detail itself
    extra_values: list[CharacterDetailValueArgs] = Field(
        default=[], max_length=constants.MAX_CHARACTER_DETAIL_VALUES - 1
    )

    # Name of the icon, list of available icons is stored on the frontend side
    icon: str | None = Field(
        None, min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$"
    )

    @field_validator("extra_values")
    def validate_extra_values(cls, extra_values):
        known = []

        for entry in extra_values:
            key = entry.get_unique_key()

            if key in known:
                raise ValueError("Duplicate values")

            known.append(key)

        return extra_values

    # Details without optional fields look the same as the ones saved before
    # these fields were added, otherwise all of them would be shown as changed
    @model_serializer(mode="wrap")
    def serialize_detail(self, handler):
        return remove_empty(
            handler(self), ["extra_values", "content", "icon", "url"]
        )


class CharacterExternalArgs(CustomModel):
    text: NonEmptyText
    url: HttpUrl

    @field_validator("url")
    def validate_url(cls, url):
        return check_url_length(url)


class CharacterFirstTitleArgs(CustomModel):
    appearance_note: str | None = Field(None, max_length=255)
    slug: str

    @field_validator("appearance_note")
    def validate_appearance_note(cls, appearance_note):
        if appearance_note is None:
            return None

        appearance_note = appearance_note.strip()

        if appearance_note == "":
            return None

        return appearance_note


class CharacterMediaArgs(CustomModel):
    title: NonEmptyText
    spoiler: bool = False
    url: str

    @field_validator("url")
    def validate_url(cls, url):
        video_id = get_youtube_id(url)

        # All links to the same video are stored in the same way
        if video_id is not None:
            return get_youtube_url(video_id)

        if not url.startswith(constants.CDN_ENDPOINT + "/"):
            raise ValueError("Invalid media url")

        return url


class CharacterRelationArgs(CustomModel):
    character_role: NonEmptyText
    related_role: NonEmptyText
    spoiler: bool = False
    slug: str


class CharacterSheetArgs(CustomModel):
    spoiler_names: list[str] = Field(default=[], max_length=50)
    first_anime_appearance: CharacterFirstTitleArgs | None = None
    first_manga_appearance: CharacterFirstTitleArgs | None = None
    first_novel_appearance: CharacterFirstTitleArgs | None = None

    details: list[CharacterDetailArgs] = Field(
        default=[], max_length=constants.MAX_CHARACTER_DETAILS
    )

    external: list[CharacterExternalArgs] = Field(
        default=[], max_length=constants.MAX_CHARACTER_EXTERNAL_LINKS
    )
    
    media: list[CharacterMediaArgs] = Field(
        default=[],
        max_length=(
            constants.MAX_CHARACTER_EXTERNAL_MEDIA + constants.MAX_CHARACTER_IMAGES
        ),
    )

    relations: list[CharacterRelationArgs] = Field(
        default=[], max_length=constants.MAX_CHARACTER_RELATIONS
    )

    article: list[dict] | None = None

    @field_validator("spoiler_names")
    def validate_text_list(cls, values):
        result = []

        for value in values:
            value = value.strip()

            if value == "" or len(value) > 255:
                raise ValueError("Invalid list value")

            if value not in result:
                result.append(value)

        return result

    @field_validator("details")
    def validate_details(cls, details):
        keys = set([entry.key.casefold() for entry in details])

        if len(keys) != len(details):
            raise ValueError("Duplicate details")

        return details

    @field_validator("external")
    def validate_external(cls, external):
        urls = set([entry.url for entry in external])

        if len(urls) != len(external):
            raise ValueError("Duplicate links")

        # Order of links has no meaning, so it's always the same
        # Keep it in sync with sort_external in utils, it sorts merged links
        return sorted(external, key=get_external_sort_key)

    @field_validator("media")
    def validate_media(cls, media):
        urls = set([entry.url for entry in media])

        if len(urls) != len(media):
            raise ValueError("Duplicate media")

        return media

    @field_validator("relations")
    def validate_relations(cls, relations):
        keys = set([(entry.slug, entry.related_role) for entry in relations])

        if len(keys) != len(relations):
            raise ValueError("Duplicate relations")

        return relations

    @field_validator("article")
    def validate_document(cls, document):
        if not document:
            return None

        try:
            Document(nodes=document)
        except ValidationError as e:
            raise ValueError(f"Invalid document structure: {e}") from e

        if calculate_document_length(document) > constants.MAX_ARTICLE_LENGTH:
            raise ValueError("Document is too long")

        return document


def get_sheet_external_urls(sheet: dict) -> set[str]:
    """Return urls of external media used in gallery and description"""

    document = sheet["article"] or []
    urls = set()

    for entry in sheet["media"]:
        if get_media_type(entry["url"]) != constants.MEDIA_IMAGE:
            urls.add(entry["url"])

    for node in find_document_videos(document):
        url = node["url"]
        video_id = get_youtube_id(url)

        # All kinds of links to the same video are counted once
        if video_id is not None:
            url = get_youtube_url(video_id)

        urls.add(url)

    return urls


# Full character sheet, which may include changes from several edits
# Values are only counted here, old data may not pass the stricter checks
class CharacterSheetLimitsArgs(CustomModelExtraIgnore):
    details: list = Field(
        default=[], max_length=constants.MAX_CHARACTER_DETAILS
    )
    relations: list = Field(
        default=[], max_length=constants.MAX_CHARACTER_RELATIONS
    )
    external: list = Field(
        default=[], max_length=constants.MAX_CHARACTER_EXTERNAL_LINKS
    )
    article: list[dict] | None = None
    media: list[dict] = []

    @model_validator(mode="after")
    def validate_media_limits(self):
        sheet = {"article": self.article, "media": self.media}

        if len(get_sheet_urls(sheet)) > constants.MAX_CHARACTER_IMAGES:
            raise ValueError("Too many images")

        external_urls = get_sheet_external_urls(sheet)

        if len(external_urls) > constants.MAX_CHARACTER_EXTERNAL_MEDIA:
            raise ValueError("Too many external media")

        return self


class CharacterEditArgs(CharacterSheetArgs):
    name_ja: str | None = Field(None, examples=["ガッツ"], max_length=255)
    name_ua: str | None = Field(None, examples=["Ґатс"], max_length=255)
    name_en: str | None = Field(None, examples=["Guts"], max_length=255)
    description_ua: str | None = Field(None, examples=["..."])
    synonyms: list[str] | None = None

    # Uploaded main image, empty value brings back the original one
    image: str | None = None

    @field_validator("image")
    def validate_image(cls, image):
        if image is None:
            return None

        if not image.startswith(constants.CDN_ENDPOINT + "/"):
            raise ValueError("Invalid image url")

        return image


class AnimeTodoArgs(QuerySearchArgs, PaginationArgs):
    media_type: list[AnimeMediaEnum] = []
    mal_id: int | None = None

    fields: list[str] = []
    sort: list[str] = []
    season: list[SeasonEnum] = []
    status: list[ContentStatusEnum] = []
    rating: list[AnimeAgeRatingEnum] = []
    years: list[int | None] = Field(
        default=[None, None], min_length=2, max_length=2
    )
    genres: list[str] = []
    studios: list[str] = []

    @field_validator("fields")
    def validate_fields(cls, fields):
        valid_fields = [
            "title_ua",
            "title_en",
            "title_original",
            "synopsis_ua",
            "synopsis_en",
        ]

        stripped = [
            field[1:] if field.startswith("-") else field for field in fields
        ]

        if len(stripped) != len(set(stripped)):
            raise ValueError("Invalid fields: duplicates")

        for field in stripped:
            if field not in valid_fields:
                raise ValueError(f"Invalid field value: {field}")

        return fields

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "title_ua",
                "title_en",
                "title_original",
                "start_date",
                "media_type",
            ],
        )

    @field_validator("years")
    def validate_years(cls, years):
        if (
            years[0] is not None
            and years[1] is not None
            and years[0] > years[1]
        ):
            raise ValueError(
                "The first year must be less than the second year."
            )

        return years


class MangaTodoArgs(QuerySearchArgs, PaginationArgs):
    media_type: list[MangaMediaEnum] = []
    mal_id: int | None = None

    fields: list[str] = []
    sort: list[str] = []
    status: list[ContentStatusEnum] = []
    years: list[int | None] = Field(
        default=[None, None], min_length=2, max_length=2
    )
    genres: list[str] = []
    magazines: list[str] = []

    @field_validator("fields")
    def validate_fields(cls, fields):
        valid_fields = [
            "title_ua",
            "title_en",
            "title_original",
            "synopsis_ua",
            "synopsis_en",
        ]

        stripped = [
            field[1:] if field.startswith("-") else field for field in fields
        ]

        if len(stripped) != len(set(stripped)):
            raise ValueError("Invalid fields: duplicates")

        for field in stripped:
            if field not in valid_fields:
                raise ValueError(f"Invalid field value: {field}")

        return fields

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "title_ua",
                "title_en",
                "title_original",
                "start_date",
                "media_type",
            ],
        )

    @field_validator("years")
    def validate_years(cls, years):
        if (
            years[0] is not None
            and years[1] is not None
            and years[0] > years[1]
        ):
            raise ValueError(
                "The first year must be less than the second year."
            )

        return years


class NovelTodoArgs(QuerySearchArgs, PaginationArgs):
    media_type: list[NovelMediaEnum] = []
    mal_id: int | None = None

    fields: list[str] = []
    sort: list[str] = []
    status: list[ContentStatusEnum] = []
    years: list[int | None] = Field(
        default=[None, None], min_length=2, max_length=2
    )
    genres: list[str] = []
    magazines: list[str] = []

    @field_validator("fields")
    def validate_fields(cls, fields):
        valid_fields = [
            "title_ua",
            "title_en",
            "title_original",
            "synopsis_ua",
            "synopsis_en",
        ]

        stripped = [
            field[1:] if field.startswith("-") else field for field in fields
        ]

        if len(stripped) != len(set(stripped)):
            raise ValueError("Invalid fields: duplicates")

        for field in stripped:
            if field not in valid_fields:
                raise ValueError(f"Invalid field value: {field}")

        return fields

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "title_ua",
                "title_en",
                "title_original",
                "start_date",
                "media_type",
            ],
        )

    @field_validator("years")
    def validate_years(cls, years):
        if (
            years[0] is not None
            and years[1] is not None
            and years[0] > years[1]
        ):
            raise ValueError(
                "The first year must be less than the second year."
            )

        return years


class CharacterTodoArgs(QuerySearchArgs, PaginationArgs):
    fields: list[str] = []
    sort: list[str] = []
    content_type: EditContentToDoEnum | None = None
    content_slug: str | None = None

    @field_validator("fields")
    def validate_fields(cls, fields):
        valid_fields = [
            "name_ua",
            "name_en",
            "name_original",
            "description_ua",
        ]

        stripped = [
            field[1:] if field.startswith("-") else field for field in fields
        ]

        if len(stripped) != len(set(stripped)):
            raise ValueError("Invalid fields: duplicates")

        for field in stripped:
            if field not in valid_fields:
                raise ValueError(f"Invalid field value: {field}")

        return fields

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "name_ua",
                "name_en",
                "name_original",
            ],
        )


class PersonTodoArgs(QuerySearchArgs, PaginationArgs):
    fields: list[str] = []
    sort: list[str] = []
    content_type: EditContentToDoEnum | None = None
    content_slug: str | None = None

    @field_validator("fields")
    def validate_fields(cls, fields):
        valid_fields = [
            "name_ua",
            "name_en",
            "name_original",
        ]

        stripped = [
            field[1:] if field.startswith("-") else field for field in fields
        ]

        if len(stripped) != len(set(stripped)):
            raise ValueError("Invalid fields: duplicates")

        for field in stripped:
            if field not in valid_fields:
                raise ValueError(f"Invalid field value: {field}")

        return fields

    @field_validator("sort")
    def validate_sort(cls, sort_list):
        return check_sort(
            sort_list,
            [
                "name_ua",
                "name_en",
                "name_original",
            ],
        )


# Response
class EditResponseBase(CustomModel):
    content_type: EditContentTypeEnum = Field(examples=["anime"])
    status: EditStatusEnum = Field(examples=["pending"])
    created: datetime_pd = Field(examples=[1693850684])
    updated: datetime_pd = Field(examples=[1693850684])
    description: str | None = Field(examples=["..."])
    edit_id: int = Field(examples=[3])
    moderator: UserResponse | None
    author: UserResponse | None
    before: dict | None
    system_edit: bool
    after: dict


class EditResponse(EditResponseBase):
    # TODO: maybe we should use Pydantic's discriminator here?
    content: (
        AnimeResponse
        | MangaResponse
        | NovelResponse
        | PersonResponse
        | CharacterResponse
    )

    comments_count: int
    reference: str


class EditSimpleResponse(EditResponseBase):
    content: dict = Field(validation_alias="content_preview")


class EditListResponse(CustomModel):
    pagination: PaginationResponse
    list: list[EditSimpleResponse]


class TodoContentIssuesInfo(CustomModel):
    title_ua_absent: bool
    title_en_absent: bool
    title_original_absent: bool
    synopsis_ua_absent: bool
    synopsis_en_absent: bool
    # Add more required fields for content: Anime, Manga, Novel
    # for example: image, link_to_content (orphan)...
    # Optional fields such as synonyms should not be present in this list


class TodoCharacterIssuesInfo(CustomModel):
    name_ua_absent: bool
    name_en_absent: bool
    name_original_absent: bool
    description_ua_absent: bool
    # Add more required fields for character


class TodoPersonIssuesInfo(CustomModel):
    name_ua_absent: bool
    name_en_absent: bool
    name_original_absent: bool
    # Add more required fields for peoples


class TodoAnimeResponse(CustomModel):
    item: AnimeResponse
    issues: TodoContentIssuesInfo

    @classmethod
    def from_(cls, anime) -> "TodoAnimeResponse":
        return cls(
            item=anime,
            issues=TodoContentIssuesInfo(
                title_ua_absent=not anime.title_ua,
                title_en_absent=not anime.title_en,
                title_original_absent=not anime.title_ja,
                synopsis_ua_absent=not anime.synopsis_ua,
                synopsis_en_absent=not anime.synopsis_en,
            ),
        )


class TodoMangaResponse(CustomModel):
    item: MangaResponse
    issues: TodoContentIssuesInfo

    @classmethod
    def from_(cls, manga) -> "TodoMangaResponse":
        return cls(
            item=manga,
            issues=TodoContentIssuesInfo(
                title_ua_absent=not manga.title_ua,
                title_en_absent=not manga.title_en,
                title_original_absent=not manga.title_original,
                synopsis_ua_absent=not manga.synopsis_ua,
                synopsis_en_absent=not manga.synopsis_en,
            ),
        )


class TodoNovelResponse(CustomModel):
    item: NovelResponse
    issues: TodoContentIssuesInfo

    @classmethod
    def from_(cls, novel) -> "TodoNovelResponse":
        return cls(
            item=novel,
            issues=TodoContentIssuesInfo(
                title_ua_absent=not novel.title_ua,
                title_en_absent=not novel.title_en,
                title_original_absent=not novel.title_original,
                synopsis_ua_absent=not novel.synopsis_ua,
                synopsis_en_absent=not novel.synopsis_en,
            ),
        )


class TodoCharacterResponse(CustomModel):
    item: CharacterResponse
    issues: TodoCharacterIssuesInfo

    @classmethod
    def from_(cls, character) -> "TodoCharacterResponse":
        description_absent = (
            character.description_ua is None and character.article is None
        )

        return cls(
            item=character,
            issues=TodoCharacterIssuesInfo(
                name_ua_absent=character.name_ua is None,
                name_en_absent=character.name_en is None,
                name_original_absent=character.name_ja is None,
                description_ua_absent=character.description_ua is None,
            ),
        )


class TodoPersonResponse(CustomModel):
    item: PersonResponse
    issues: TodoPersonIssuesInfo

    @classmethod
    def from_(cls, person) -> "TodoPersonResponse":
        return cls(
            item=person,
            issues=TodoPersonIssuesInfo(
                name_ua_absent=not person.name_ua,
                name_en_absent=not person.name_en,
                name_original_absent=not person.name_native,
            ),
        )


class TodoAnimeListResponse(CustomModel):
    list: list[TodoAnimeResponse]
    pagination: PaginationResponse


class TodoMangaListResponse(CustomModel):
    list: list[TodoMangaResponse]
    pagination: PaginationResponse


class TodoNovelListResponse(CustomModel):
    list: list[TodoNovelResponse]
    pagination: PaginationResponse


class TodoCharacterListResponse(CustomModel):
    list: list[TodoCharacterResponse]
    pagination: PaginationResponse


class TodoPersonListResponse(CustomModel):
    list: list[TodoPersonResponse]
    pagination: PaginationResponse
