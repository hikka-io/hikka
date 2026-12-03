from app import constants
from app.models import (
    AnimeCharacter,
    MangaCharacter,
    NovelCharacter,
    CharacterEdit,
    PersonEdit,
    AnimeEdit,
    MangaEdit,
    NovelEdit,
    Anime,
    Manga,
    Novel
)

CONTENT_TYPE_TO_EDIT_MODEL = {
    constants.CONTENT_CHARACTER: CharacterEdit,
    constants.CONTENT_PERSON: PersonEdit,
    constants.CONTENT_ANIME: AnimeEdit,
    constants.CONTENT_MANGA: MangaEdit,
    constants.CONTENT_NOVEL: NovelEdit,
}

CONTENT_TO_MODEL = {
    constants.CONTENT_ANIME: Anime,
    constants.CONTENT_MANGA: Manga,
    constants.CONTENT_NOVEL: Novel,
}

FIRST_CONTENT_APPEARANCE_TO_MODEL = {
    "first_anime_appearance": Anime,
    "first_manga_appearance": Manga,
    "first_novel_appearance": Novel,
}

# Titles of the character: model, link table and its column with the title
CHARACTER_TITLE_JOIN_MODELS = [
    (Anime, AnimeCharacter, AnimeCharacter.anime_id),
    (Manga, MangaCharacter, MangaCharacter.manga_id),
    (Novel, NovelCharacter, NovelCharacter.novel_id),
]

FIRST_CONTENT_APPEARANCE_TO_JOIN_MODEL = {
    "first_anime_appearance": (Anime, AnimeCharacter, AnimeCharacter.anime_id),
    "first_manga_appearance": (Manga, MangaCharacter, MangaCharacter.manga_id),
    "first_novel_appearance": (Novel, NovelCharacter, NovelCharacter.novel_id),
}
