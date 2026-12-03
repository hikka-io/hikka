from client_requests import request_create_edit
from client_requests import request_accept_edit
from sqlalchemy import select, desc
from fastapi import status
from app import constants

from app.models import (
    CharacterRelation,
    CharacterMedia,
    UserEditStats,
    Character,
    Anime,
    Manga,
    Edit,
    Log,
)


ANIME_SLUG = "fullmetal-alchemist-brotherhood-fc524a"
MANGA_SLUG = "fullmetal-alchemist-7ef8d2"
CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"
MUSTANG_SLUG = "roy-mustang-0dfa24"
VIDEO_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
OTHER_VIDEO_URL = "https://www.youtube.com/watch?v=9bZkp7q19f0"


async def create_character_edit(client, token, after, auto=False):
    return await request_create_edit(
        client,
        token,
        "character",
        CHARACTER_SLUG,
        {"after": after, "auto": auto},
    )


async def get_character(test_session, slug=CHARACTER_SLUG):
    character = await test_session.scalar(
        select(Character).filter(Character.slug == slug)
    )

    await test_session.refresh(character)

    return character


async def get_media(test_session, character):
    result = await test_session.scalars(
        select(CharacterMedia)
        .filter(CharacterMedia.character_id == character.id)
        .order_by(CharacterMedia.position)
        # Rows may be cached in the session from previous reads
        .execution_options(populate_existing=True)
    )

    return result.all()


async def get_relations(test_session, character):
    result = await test_session.scalars(
        select(CharacterRelation)
        .filter(CharacterRelation.character_id == character.id)
        .order_by(CharacterRelation.position)
        # Rows may be cached in the session from previous reads
        .execution_options(populate_existing=True)
    )

    return result.all()


async def test_edit_character_accept(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_manga,
    aggregator_manga_info,
    create_test_user,
    get_test_token,
    moderator_user,
    moderator_token,
    test_session,
):
    article = [
        {"type": "h3", "children": [{"text": "Історія"}]},
        {"type": "p", "children": [{"text": "Молодший брат Едварда"}]},
    ]

    # Create edit with every field of the sheet
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "name_ua": "Альфонс Елрік",
            "synonyms": ["Ал"],
            "spoiler_names": ["Обладунок"],
            "details": [
                {"key": "Вік", "value": "14", "icon": "cake"},
                {"key": "Статус", "value": "Живий", "spoiler": True},
            ],
            "external": [
                {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"},
            ],
            "media": [
                {"title": "Трейлер", "url": VIDEO_URL},
                {"title": "Опенінг", "url": OTHER_VIDEO_URL, "spoiler": True},
            ],
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "молодший брат",
                    "related_role": "старший брат",
                },
                {
                    "slug": MUSTANG_SLUG,
                    "character_role": "союзник",
                    "related_role": "полковник",
                    "spoiler": True,
                },
            ],
            "first_anime_appearance": {
                "slug": ANIME_SLUG,
                "appearance_note": "Епізод 1",
            },
            "first_manga_appearance": {"slug": MANGA_SLUG},
            "article": article,
        },
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # Accept edit
    response = await request_accept_edit(client, moderator_token, edit_id)

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_ACCEPTED
    assert response.json()["moderator"]["username"] == "moderator"

    # Final changes are stored in the edit
    assert response.json()["before"]["name_ua"] is None
    assert response.json()["after"]["name_ua"] == "Альфонс Елрік"
    assert response.json()["after"]["article"] == article
    assert response.json()["before"]["media"] == []

    # Check simple fields
    character = await get_character(test_session)

    assert character.name_ua == "Альфонс Елрік"
    assert character.synonyms == ["Ал"]
    assert character.spoiler_names == ["Обладунок"]
    assert character.article == article
    assert character.needs_search_update is True

    assert character.details == [
        {"key": "Вік", "value": "14", "icon": "cake", "spoiler": False},
        {"key": "Статус", "value": "Живий", "spoiler": True},
    ]

    assert character.external == [
        {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"}
    ]

    # Check first appearances
    anime = await test_session.scalar(
        select(Anime).filter(Anime.slug == ANIME_SLUG)
    )

    manga = await test_session.scalar(
        select(Manga).filter(Manga.slug == MANGA_SLUG)
    )

    assert character.first_anime_appearance_id == anime.id
    assert character.first_anime_appearance_note == "Епізод 1"
    assert character.first_manga_appearance_id == manga.id
    assert character.first_manga_appearance_note is None
    assert character.first_novel_appearance_id is None

    # Check gallery
    media = await get_media(test_session, character)

    assert len(media) == 2

    assert media[0].type == constants.MEDIA_YOUTUBE
    assert media[0].external_url == VIDEO_URL
    assert media[0].image_id is None
    assert media[0].title == "Трейлер"
    assert media[0].spoiler is False
    assert media[0].position == 0

    assert media[1].external_url == OTHER_VIDEO_URL
    assert media[1].spoiler is True
    assert media[1].position == 1

    # Check relations
    relations = await get_relations(test_session, character)
    brother = await get_character(test_session, BROTHER_SLUG)
    mustang = await get_character(test_session, MUSTANG_SLUG)

    assert len(relations) == 2

    assert relations[0].related_id == brother.id
    assert relations[0].character_role == "молодший брат"
    assert relations[0].related_role == "старший брат"
    assert relations[0].spoiler is False

    assert relations[1].related_id == mustang.id
    assert relations[1].spoiler is True

    # Relation is stored only on the edited character
    assert await get_relations(test_session, brother) == []

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_EDIT_ACCEPT
    assert log.user == moderator_user

    # Check stats of the author
    stats = await test_session.scalar(
        select(UserEditStats).filter(UserEditStats.user == create_test_user)
    )

    assert stats.accepted == 1


async def test_edit_character_accept_bad_permission(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK

    # Regular user can't accept edits
    response = await request_accept_edit(
        client, get_test_token, response.json()["edit_id"]
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"

    # Character stays the same
    character = await get_character(test_session)
    assert character.name_ua is None


async def test_edit_character_accept_remove_values(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_moderator,
    get_test_token,
    test_session,
):
    # Fill in the sheet first
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "details": [{"key": "Вік", "value": "14"}],
            "media": [{"title": "Трейлер", "url": VIDEO_URL}],
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "брат",
                    "related_role": "брат",
                }
            ],
            "first_anime_appearance": {
                "slug": ANIME_SLUG,
                "appearance_note": "Епізод 1",
            },
            "article": [{"type": "p", "children": [{"text": "Опис"}]}],
        },
        auto=True,
    )

    assert response.status_code == status.HTTP_200_OK

    # Now remove everything
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "details": [],
            "media": [],
            "relations": [],
            "first_anime_appearance": None,
            "article": None,
        },
        auto=True,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_ACCEPTED

    character = await get_character(test_session)

    assert character.details == []
    assert character.article is None
    assert character.first_anime_appearance_id is None
    assert character.first_anime_appearance_note is None

    assert await get_media(test_session, character) == []
    assert await get_relations(test_session, character) == []


async def test_edit_character_accept_update_existing_items(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user_moderator,
    get_test_token,
    test_session,
):
    relation = {
        "slug": BROTHER_SLUG,
        "character_role": "брат",
        "related_role": "брат",
    }

    response = await create_character_edit(
        client,
        get_test_token,
        {
            "media": [{"title": "Трейлер", "url": VIDEO_URL}],
            "relations": [relation],
        },
        auto=True,
    )

    assert response.status_code == status.HTTP_200_OK

    character = await get_character(test_session)
    old_media = await get_media(test_session, character)
    old_relations = await get_relations(test_session, character)

    # Change title, spoiler and role of the same items
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "media": [
                {"title": "Новий трейлер", "url": VIDEO_URL, "spoiler": True}
            ],
            "relations": [
                {**relation, "character_role": "молодший брат"},
            ],
        },
        auto=True,
    )

    assert response.status_code == status.HTTP_200_OK

    media = await get_media(test_session, character)
    relations = await get_relations(test_session, character)

    # Rows are updated in place
    assert len(media) == 1
    assert media[0].id == old_media[0].id
    assert media[0].title == "Новий трейлер"
    assert media[0].spoiler is True

    assert len(relations) == 1
    assert relations[0].id == old_relations[0].id
    assert relations[0].character_role == "молодший брат"


async def test_edit_character_accept_bad_empty_edit(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
):
    # Two users propose the same change
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK
    first_edit_id = response.json()["edit_id"]

    response = await create_character_edit(
        client, get_dummy_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK
    second_edit_id = response.json()["edit_id"]

    response = await request_accept_edit(client, moderator_token, first_edit_id)
    assert response.status_code == status.HTTP_200_OK

    # Second edit has nothing to change anymore
    response = await request_accept_edit(
        client, moderator_token, second_edit_id
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:empty_edit"


async def test_edit_character_accept_bad_limit_after_merge(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    first_details = []
    second_details = []

    # Each edit is within limits on its own
    for index in range(30):
        first_details.append({"key": f"Перша {index}", "value": "Значення"})
        second_details.append({"key": f"Друга {index}", "value": "Значення"})

    response = await create_character_edit(
        client, get_test_token, {"details": first_details}
    )

    assert response.status_code == status.HTTP_200_OK
    first_edit_id = response.json()["edit_id"]

    response = await create_character_edit(
        client, get_dummy_token, {"details": second_details}
    )

    assert response.status_code == status.HTTP_200_OK
    second_edit_id = response.json()["edit_id"]

    response = await request_accept_edit(client, moderator_token, first_edit_id)
    assert response.status_code == status.HTTP_200_OK

    # Merged sheet would have 60 details
    response = await request_accept_edit(
        client, moderator_token, second_edit_id
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:bad_edit"

    # Second edit is still pending
    edit = await test_session.scalar(
        select(Edit).filter(Edit.edit_id == second_edit_id)
    )

    assert edit.status == constants.EDIT_PENDING

    character = await get_character(test_session)
    assert len(character.details) == 30


async def test_edit_character_accept_related_character_gone(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user,
    get_test_token,
    moderator_token,
    test_session,
):
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "name_ua": "Альфонс",
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "брат",
                    "related_role": "брат",
                }
            ],
        },
    )

    assert response.status_code == status.HTTP_200_OK

    # Related character disappears while edit is pending
    brother = await get_character(test_session, BROTHER_SLUG)
    brother.orphan = True

    test_session.add(brother)
    await test_session.commit()

    response = await request_accept_edit(
        client, moderator_token, response.json()["edit_id"]
    )

    assert response.status_code == status.HTTP_200_OK

    # The rest of the edit is applied, relation is skipped
    character = await get_character(test_session)

    assert character.name_ua == "Альфонс"
    assert await get_relations(test_session, character) == []
