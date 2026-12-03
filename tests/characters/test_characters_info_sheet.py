from client_requests import request_characters_info
from client_requests import request_create_edit
from sqlalchemy import select
from fastapi import status

from app.models import (
    Character,
    Anime,
)


ANIME_SLUG = "fullmetal-alchemist-brotherhood-fc524a"
MANGA_SLUG = "fullmetal-alchemist-7ef8d2"
CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"
MUSTANG_SLUG = "roy-mustang-0dfa24"
VIDEO_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


async def fill_sheet(client, token, after, slug=CHARACTER_SLUG):
    """Apply values to the character right away"""

    response = await request_create_edit(
        client,
        token,
        "character",
        slug,
        {"after": after, "auto": True},
    )

    assert response.status_code == status.HTTP_200_OK


async def test_characters_info_sheet_defaults(client, aggregator_characters):
    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    # Character without extended information
    data = response.json()

    assert data["spoiler_names"] == []
    assert data["details"] == []
    assert data["external"] == []
    assert data["media"] == []
    assert data["relations"] == []
    assert data["voice_actors"] == []
    assert data["article"] is None
    assert data["first_anime_appearance"] is None
    assert data["first_manga_appearance"] is None
    assert data["first_novel_appearance"] is None


async def test_characters_info_sheet(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_manga,
    aggregator_manga_info,
    create_test_user_moderator,
    get_test_token,
):
    article = [{"type": "p", "children": [{"text": "Опис"}]}]

    await fill_sheet(
        client,
        get_test_token,
        {
            "spoiler_names": ["Обладунок"],
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "icon": "cake",
                    "content": {"content_type": "anime", "slug": ANIME_SLUG},
                    "extra_values": [
                        {
                            "value": "15",
                            "content": {
                                "content_type": "manga",
                                "slug": MANGA_SLUG,
                            },
                        },
                        {
                            "value": "16",
                            "url": "https://example.com/",
                            "spoiler": True,
                        },
                    ],
                },
            ],
            "external": [
                {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"},
            ],
            "media": [{"title": "Трейлер", "url": VIDEO_URL, "spoiler": True}],
            "first_anime_appearance": {
                "slug": ANIME_SLUG,
                "appearance_note": "Епізод 1",
            },
            "first_manga_appearance": {"slug": MANGA_SLUG},
            "article": article,
        },
    )

    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    data = response.json()

    assert data["spoiler_names"] == ["Обладунок"]
    assert data["article"] == article

    assert data["external"] == [
        {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"}
    ]

    # Media has its type
    assert data["media"] == [
        {
            "type": "youtube",
            "title": "Трейлер",
            "url": VIDEO_URL,
            "spoiler": True,
        }
    ]

    # Titles in details are shown with their names
    detail = data["details"][0]

    assert detail["key"] == "Вік"
    assert detail["value"] == "14"
    assert detail["icon"] == "cake"
    assert detail["content"]["content_type"] == "anime"
    assert detail["content"]["slug"] == ANIME_SLUG
    assert detail["content"]["title_en"] == "Fullmetal Alchemist: Brotherhood"

    assert detail["extra_values"][0]["content"]["slug"] == MANGA_SLUG
    assert detail["extra_values"][0]["content"]["content_type"] == "manga"
    # Empty optional fields are left out
    assert "content" not in detail["extra_values"][1]
    assert detail["extra_values"][1]["url"] == "https://example.com/"

    # Only the value marked as a spoiler is hidden
    assert "spoiler" not in detail["extra_values"][0]
    assert detail["extra_values"][1]["spoiler"] is True

    # First appearances are shown with title information
    anime = data["first_anime_appearance"]

    assert anime["slug"] == ANIME_SLUG
    assert anime["data_type"] == "anime"
    assert anime["appearance_note"] == "Епізод 1"
    assert anime["title_original"] == "Fullmetal Alchemist: Brotherhood"

    manga = data["first_manga_appearance"]

    assert manga["slug"] == MANGA_SLUG
    assert manga["data_type"] == "manga"
    assert manga["appearance_note"] is None
    assert manga["title_original"] == "Fullmetal Alchemist"

    assert data["first_novel_appearance"] is None


async def test_characters_info_sheet_deleted_title(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_moderator,
    get_test_token,
    test_session,
):
    await fill_sheet(
        client,
        get_test_token,
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "content": {"content_type": "anime", "slug": ANIME_SLUG},
                }
            ],
            "first_anime_appearance": {"slug": ANIME_SLUG},
        },
    )

    # Anime is deleted later
    anime = await test_session.scalar(
        select(Anime).filter(Anime.slug == ANIME_SLUG)
    )

    anime.deleted = True

    test_session.add(anime)
    await test_session.commit()

    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    # Deleted title is hidden, the value stays
    assert response.json()["first_anime_appearance"] is None
    assert response.json()["details"][0]["value"] == "14"
    assert "content" not in response.json()["details"][0]


async def test_characters_info_sheet_relations(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user_moderator,
    get_test_token,
):
    await fill_sheet(
        client,
        get_test_token,
        {
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "молодший брат",
                    "related_role": "старший брат",
                    "spoiler": True,
                }
            ]
        },
    )

    # Relation is shown as it was set
    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    relations = response.json()["relations"]

    assert len(relations) == 1
    assert relations[0]["character"]["slug"] == BROTHER_SLUG
    assert relations[0]["character_role"] == "молодший брат"
    assert relations[0]["related_role"] == "старший брат"
    assert relations[0]["spoiler"] is True
    assert relations[0]["derived"] is False

    # Other character shows it with the roles swapped
    response = await request_characters_info(client, BROTHER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    relations = response.json()["relations"]

    assert len(relations) == 1
    assert relations[0]["character"]["slug"] == CHARACTER_SLUG
    assert relations[0]["character_role"] == "старший брат"
    assert relations[0]["related_role"] == "молодший брат"
    assert relations[0]["spoiler"] is True
    assert relations[0]["derived"] is True


async def test_characters_info_sheet_relations_both_sides(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user_moderator,
    get_test_token,
):
    # Same relation is set on both characters
    await fill_sheet(
        client,
        get_test_token,
        {
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "молодший брат",
                    "related_role": "старший брат",
                }
            ]
        },
    )

    await fill_sheet(
        client,
        get_test_token,
        {
            "relations": [
                {
                    "slug": CHARACTER_SLUG,
                    "character_role": "старший брат",
                    "related_role": "молодший брат",
                }
            ]
        },
        slug=BROTHER_SLUG,
    )

    # It isn't shown twice
    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    relations = response.json()["relations"]

    assert len(relations) == 1
    assert relations[0]["derived"] is False


async def test_characters_info_sheet_orphan_relation(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user_moderator,
    get_test_token,
    test_session,
):
    await fill_sheet(
        client,
        get_test_token,
        {
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "брат",
                    "related_role": "брат",
                },
                {
                    "slug": MUSTANG_SLUG,
                    "character_role": "союзник",
                    "related_role": "полковник",
                },
            ]
        },
    )

    # One of the related characters becomes orphan
    brother = await test_session.scalar(
        select(Character).filter(Character.slug == BROTHER_SLUG)
    )

    brother.orphan = True

    test_session.add(brother)
    await test_session.commit()

    response = await request_characters_info(client, CHARACTER_SLUG)

    assert response.status_code == status.HTTP_200_OK

    slugs = []

    for relation in response.json()["relations"]:
        slugs.append(relation["character"]["slug"])

    assert slugs == [MUSTANG_SLUG]


async def test_characters_info_sheet_voice_actors(
    client,
    aggregator_characters,
    aggregator_people,
    aggregator_anime,
    aggregator_anime_info,
):
    # Levi is voiced by the same people in every season
    response = await request_characters_info(client, "levi-565409")

    assert response.status_code == status.HTTP_200_OK

    voice_actors = response.json()["voice_actors"]
    pairs = set()

    for voice in voice_actors:
        pairs.add((voice["person"]["slug"], voice["language"]))

    # Each person is shown once per language
    assert len(voice_actors) == 2
    assert len(pairs) == 2

    languages = []

    for voice in voice_actors:
        languages.append(voice["language"])

    assert sorted(languages) == ["en", "ja"]
