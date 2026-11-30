from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, with_loader_criteria

from app import constants
from app.models import (Anime, AnimeCharacter, AnimeVoice, AnimeWatch,
                        Character, CharacterMedia, CharacterRelation, Manga,
                        MangaCharacter, MangaRead, Novel, NovelCharacter,
                        NovelRead, Person, User)
from app.service import anime_loadonly


async def get_character_by_slug(
    session: AsyncSession, slug: str
) -> Character | None:
    return await session.scalar(
        select(Character).filter(
            Character.slug == slug.lower(),
            Character.orphan == False,  # noqa: E712
        )
    )


async def search_total(session: AsyncSession):
    return await session.scalar(
        select(func.count(Character.id)).filter(
            Character.orphan == False,  # noqa: E712
        )
    )


async def characters_search(
    session: AsyncSession,
    limit: int,
    offset: int,
):
    return await session.scalars(
        select(Character)
        .filter(
            Character.orphan == False,  # noqa: E712
        )
        .order_by(desc("favorites"), desc("content_id"))
        .limit(limit)
        .offset(offset)
    )


async def character_anime(
    session: AsyncSession,
    character: Character,
    request_user: User | None,
    limit: int,
    offset: int,
):
    return await session.scalars(
        select(AnimeCharacter)
        .filter(AnimeCharacter.character == character)
        .join(Anime)
        .filter(Anime.deleted == False)  # noqa: E712
        .options(
            anime_loadonly(joinedload(AnimeCharacter.anime)).joinedload(
                Anime.watch
            ),
            with_loader_criteria(
                AnimeWatch,
                AnimeWatch.user_id == request_user.id if request_user else None,
            ),
        )
        .order_by(
            desc(Anime.score), desc(Anime.scored_by), desc(Anime.content_id)
        )
        .limit(limit)
        .offset(offset)
    )


async def character_manga(
    session: AsyncSession,
    character: Character,
    request_user: User | None,
    limit: int,
    offset: int,
):
    return await session.scalars(
        select(MangaCharacter)
        .filter(MangaCharacter.character == character)
        .join(Manga)
        .filter(Manga.deleted == False)  # noqa: E712
        .options(
            joinedload(MangaCharacter.manga).joinedload(Manga.read),
            with_loader_criteria(
                MangaRead,
                MangaRead.user_id == request_user.id if request_user else None,
            ),
        )
        .order_by(
            desc(Manga.score), desc(Manga.scored_by), desc(Manga.content_id)
        )
        .limit(limit)
        .offset(offset)
    )


async def character_novel(
    session: AsyncSession,
    character: Character,
    request_user: User | None,
    limit: int,
    offset: int,
):
    return await session.scalars(
        select(NovelCharacter)
        .filter(NovelCharacter.character == character)
        .join(Novel)
        .filter(Novel.deleted == False)  # noqa: E712
        .options(
            joinedload(NovelCharacter.novel).joinedload(Novel.read),
            with_loader_criteria(
                NovelRead,
                NovelRead.user_id == request_user.id if request_user else None,
            ),
        )
        .order_by(
            desc(Novel.score), desc(Novel.scored_by), desc(Novel.content_id)
        )
        .limit(limit)
        .offset(offset)
    )


async def character_voices(
    session: AsyncSession,
    character: Character,
    request_user: User | None,
    limit: int,
    offset: int,
):
    return await session.scalars(
        select(AnimeVoice)
        .filter(AnimeVoice.character == character)
        .join(Anime)
        .filter(Anime.deleted == False)  # noqa: E712
        .options(
            anime_loadonly(joinedload(AnimeVoice.anime)).joinedload(
                Anime.watch
            ),
            with_loader_criteria(
                AnimeWatch,
                AnimeWatch.user_id == request_user.id if request_user else None,
            ),
        )
        .options(joinedload(AnimeVoice.person))
        .order_by(
            desc(Anime.score),
            desc(Anime.scored_by),
            desc(Anime.content_id),
            desc(AnimeVoice.id),
        )
        .limit(limit)
        .offset(offset)
    )


async def character_info(session: AsyncSession, character: Character):
    info = {
        "comments_count": character.comments_count,
        "voices_count": character.voices_count,
        "anime_count": character.anime_count,
        "manga_count": character.manga_count,
        "novel_count": character.novel_count,
        "data_type": character.data_type,
        "image": character.image,
        "slug": character.slug,
    }

    for field in constants.CHARACTER_BASE_FIELDS:
        info[field] = getattr(character, field)

    info["first_anime_appearance"] = await get_first_appearance_title(
        session,
        Anime,
        character.first_anime_appearance_id,
        character.first_anime_appearance_note,
    )

    info["first_manga_appearance"] = await get_first_appearance_title(
        session,
        Manga,
        character.first_manga_appearance_id,
        character.first_manga_appearance_note,
    )

    info["first_novel_appearance"] = await get_first_appearance_title(
        session,
        Novel,
        character.first_novel_appearance_id,
        character.first_novel_appearance_note,
    )

    info["article"] = character.article
    info["voice_actors"] = await get_voice_actors(session, character)
    info["relations"] = await get_relations(session, character)
    info["media"] = await get_media(session, character)
    info["external"] = character.external
    info["details"] = character.details

    return info


async def get_media(session: AsyncSession, character: Character):
    result = await session.scalars(
        select(CharacterMedia)
        .filter(CharacterMedia.character_id == character.id)
        .order_by(CharacterMedia.position)
    )

    media = []

    for entry in result:
        media.append(
            {
                "spoiler": entry.spoiler,
                "title": entry.title,
                "type": entry.type,
                "url": entry.url,
            }
        )

    return media


async def get_relations(session: AsyncSession, character: Character):
    """Return own relations and the ones set on other characters"""

    own = await session.execute(
        select(CharacterRelation, Character)
        .join(Character, Character.id == CharacterRelation.related_id)
        .filter(
            CharacterRelation.character_id == character.id,
            Character.orphan == False,  # noqa: E712
        )
        .order_by(CharacterRelation.position, CharacterRelation.id)
    )

    incoming = await session.execute(
        select(CharacterRelation, Character)
        .join(Character, Character.id == CharacterRelation.character_id)
        .filter(
            CharacterRelation.related_id == character.id,
            Character.orphan == False,  # noqa: E712
        )
        .order_by(CharacterRelation.position, CharacterRelation.id)
    )

    relations = []
    known = set()

    for relation, related in own:
        known.add((related.id, relation.related_role))

        relations.append(
            {
                "character_role": relation.character_role,
                "related_role": relation.related_role,
                "spoiler": relation.spoiler,
                "character": related,
                "derived": False,
            }
        )

    for relation, related in incoming:
        # Relation is already set on this character
        if (related.id, relation.character_role) in known:
            continue

        # Roles are swapped because we look at it from the other side
        relations.append(
            {
                "character_role": relation.related_role,
                "related_role": relation.character_role,
                "spoiler": relation.spoiler,
                "character": related,
                "derived": True,
            }
        )

    return relations


async def get_voice_actors(session: AsyncSession, character: Character):
    result = await session.execute(
        select(Person, AnimeVoice.language)
        .join(AnimeVoice, AnimeVoice.person_id == Person.id)
        .join(Anime, Anime.id == AnimeVoice.anime_id)
        .filter(
            AnimeVoice.character_id == character.id,
            Anime.deleted == False,  # noqa: E712
        )
        .order_by(desc(Anime.scored_by), desc(Anime.content_id), Person.id)
    )

    voice_actors = []
    known = set()

    # Removing duplicates from seasonal anime
    for person, language in result:
        if (person.id, language) in known:
            continue

        known.add((person.id, language))
        voice_actors.append({"person": person, "language": language})

    return voice_actors


async def get_first_appearance_title(
    session: AsyncSession, model, title_id, appearance_note: str | None
):
    if title_id is None:
        return None

    title = await session.scalar(
        select(model).filter(
            model.id == title_id,
            model.deleted == False,  # noqa: E712
        )
    )

    if title is None:
        return None

    # TODO: rename anime's column "title_ja" to "title_original"
    if model is Anime:
        title_original = title.title_ja
    else:
        title_original = title.title_original

    return {
        "appearance_note": appearance_note,
        "title_original": title_original,
        "data_type": title.data_type,
        "title_ua": title.title_ua,
        "title_en": title.title_en,
        "image": title.image,
        "slug": title.slug,
    }

