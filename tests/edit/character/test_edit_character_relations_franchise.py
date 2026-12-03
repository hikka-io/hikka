from client_requests import request_update_edit
from client_requests import request_create_edit
from sqlalchemy import select
from app.utils import utcnow
from fastapi import status

from app.models import (
    CharacterRelation,
    AnimeCharacter,
    MangaCharacter,
    Franchise,
    Character,
    Anime,
    Manga,
)


CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"
OTHER_SLUG = "levi-565409"
STRANGER_SLUG = "hitori-gotou-cadd70"

FMA_ANIME_SLUG = "fullmetal-alchemist-brotherhood-fc524a"
STEINS_GATE_SLUG = "steinsgate-f29797"
BERSERK_SLUG = "berserk-fb9fbd"


def relation_to(slug):
    return {"slug": slug, "character_role": "друг", "related_role": "друг"}


async def create_relations_edit(client, token, slugs):
    relations = []

    for slug in slugs:
        relations.append(relation_to(slug))

    return await request_create_edit(
        client,
        token,
        "character",
        CHARACTER_SLUG,
        {"after": {"relations": relations}},
    )


async def get_by_slug(session, model, slug):
    return await session.scalar(select(model).filter(model.slug == slug))


async def add_anime_character(session, anime_slug, character_slug):
    """Character appears in the anime"""

    anime = await get_by_slug(session, Anime, anime_slug)
    character = await get_by_slug(session, Character, character_slug)

    session.add(AnimeCharacter(anime=anime, character=character, main=False))
    await session.commit()


async def add_manga_character(session, manga_slug, character_slug):
    """Character appears in the manga"""

    manga = await get_by_slug(session, Manga, manga_slug)
    character = await get_by_slug(session, Character, character_slug)

    session.add(MangaCharacter(manga=manga, character=character, main=False))
    await session.commit()


async def create_franchise(session, anime_slugs, manga_slugs):
    """Titles of different content types in one franchise"""

    franchise = Franchise(content_id="test-franchise", updated=utcnow())
    session.add(franchise)
    await session.flush()

    for slug in anime_slugs:
        anime = await get_by_slug(session, Anime, slug)
        anime.franchise_id = franchise.id

    for slug in manga_slugs:
        manga = await get_by_slug(session, Manga, slug)
        manga.franchise_id = franchise.id

    await session.commit()


async def test_edit_character_relation_other_franchise(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    await add_anime_character(test_session, FMA_ANIME_SLUG, CHARACTER_SLUG)
    await add_anime_character(test_session, STEINS_GATE_SLUG, OTHER_SLUG)

    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG]
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:relation_other_franchise"


async def test_edit_character_relation_character_without_titles(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    # Neither character appears in any title
    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG]
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:relation_other_franchise"


async def test_edit_character_relation_same_franchise(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_manga,
    create_test_user,
    get_test_token,
    test_session,
):
    # Anime and manga of one franchise, each character is in one of them
    await create_franchise(test_session, [FMA_ANIME_SLUG], [BERSERK_SLUG])
    await add_anime_character(test_session, FMA_ANIME_SLUG, CHARACTER_SLUG)
    await add_manga_character(test_session, BERSERK_SLUG, OTHER_SLUG)

    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG]
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["after"]["relations"][0]["slug"] == OTHER_SLUG


async def test_edit_character_relation_shared_title(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    # Title without a franchise, both characters appear in it
    await add_anime_character(test_session, STEINS_GATE_SLUG, CHARACTER_SLUG)
    await add_anime_character(test_session, STEINS_GATE_SLUG, OTHER_SLUG)

    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG]
    )

    assert response.status_code == status.HTTP_200_OK


async def test_edit_character_relation_deleted_title(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    await add_anime_character(test_session, STEINS_GATE_SLUG, CHARACTER_SLUG)
    await add_anime_character(test_session, STEINS_GATE_SLUG, OTHER_SLUG)

    # Deleted title doesn't connect characters
    anime = await get_by_slug(test_session, Anime, STEINS_GATE_SLUG)
    anime.deleted = True
    await test_session.commit()

    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG]
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:relation_other_franchise"


async def test_edit_character_relation_existing_not_checked(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    await add_anime_character(test_session, FMA_ANIME_SLUG, CHARACTER_SLUG)
    await add_anime_character(test_session, FMA_ANIME_SLUG, BROTHER_SLUG)

    # Relation saved before the rule, the character is from another franchise
    character = await get_by_slug(test_session, Character, CHARACTER_SLUG)
    other = await get_by_slug(test_session, Character, OTHER_SLUG)

    test_session.add(
        CharacterRelation(
            character_id=character.id,
            related_id=other.id,
            character_role="друг",
            related_role="друг",
        )
    )
    await test_session.commit()

    # Old relation doesn't block the new one
    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG, BROTHER_SLUG]
    )

    assert response.status_code == status.HTTP_200_OK

    # Every new character is still checked
    response = await create_relations_edit(
        client, get_test_token, [OTHER_SLUG, BROTHER_SLUG, STRANGER_SLUG]
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:relation_other_franchise"


async def test_edit_character_relation_update(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    await add_anime_character(test_session, FMA_ANIME_SLUG, CHARACTER_SLUG)
    await add_anime_character(test_session, FMA_ANIME_SLUG, BROTHER_SLUG)

    response = await create_relations_edit(
        client, get_test_token, [BROTHER_SLUG]
    )

    assert response.status_code == status.HTTP_200_OK

    edit_id = response.json()["edit_id"]

    # Character from another franchise can't be added by the update either
    response = await request_update_edit(
        client,
        get_test_token,
        edit_id,
        {
            "after": {
                "relations": [
                    relation_to(BROTHER_SLUG),
                    relation_to(OTHER_SLUG),
                ]
            }
        },
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:relation_other_franchise"
