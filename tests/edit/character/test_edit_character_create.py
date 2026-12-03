from client_requests import request_create_edit
from sqlalchemy import select, desc
from fastapi import status
from app import constants

from app.models import (
    CharacterRelation,
    CharacterMedia,
    CharacterEdit,
    Character,
    Log,
)


ANIME_SLUG = "fullmetal-alchemist-brotherhood-fc524a"
MANGA_SLUG = "fullmetal-alchemist-7ef8d2"
CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"
VIDEO_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


async def create_character_edit(client, token, after, slug=CHARACTER_SLUG):
    return await request_create_edit(
        client,
        token,
        "character",
        slug,
        {"after": after},
    )


async def test_edit_character_create_full_sheet(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_manga,
    aggregator_manga_info,
    create_test_user,
    get_test_token,
    test_session,
):
    # Propose every field of the character sheet at once
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "name_ua": "Альфонс Елрік",
            "spoiler_names": ["Обладунок"],
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "icon": "cake",
                    "content": {"content_type": "anime", "slug": ANIME_SLUG},
                    "extra_values": [{"value": "15"}],
                },
                {"key": "Зріст", "value": "140 см", "spoiler": True},
            ],
            "external": [
                {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"},
            ],
            "media": [{"title": "Трейлер", "url": VIDEO_URL}],
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "молодший брат",
                    "related_role": "старший брат",
                }
            ],
            "first_anime_appearance": {
                "slug": ANIME_SLUG,
                "appearance_note": "Епізод 1",
            },
            "first_manga_appearance": {
                "slug": MANGA_SLUG,
                "appearance_note": "Розділ 1",
            },
            "article": [{"type": "p", "children": [{"text": "Опис"}]}],
        },
    )

    # Check status and data
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_PENDING
    assert response.json()["content_type"] == constants.CONTENT_CHARACTER

    after = response.json()["after"]
    before = response.json()["before"]

    # Only changed fields are stored in the edit
    assert set(after.keys()) == {
        "name_ua",
        "spoiler_names",
        "details",
        "external",
        "media",
        "relations",
        "first_anime_appearance",
        "first_manga_appearance",
        "article",
    }

    assert set(before.keys()) == set(after.keys())

    # Before holds values of the character when author has started
    assert before["name_ua"] is None
    assert before["details"] == []
    assert before["media"] == []
    assert before["relations"] == []
    assert before["article"] is None
    assert before["first_anime_appearance"] is None

    assert after["details"][0]["extra_values"] == [{"value": "15"}]
    assert after["details"][1]["spoiler"] is True
    assert after["relations"][0]["slug"] == BROTHER_SLUG
    assert after["first_manga_appearance"]["appearance_note"] == "Розділ 1"

    # Character isn't changed until edit is accepted
    character = await test_session.scalar(
        select(Character).filter(Character.slug == CHARACTER_SLUG)
    )

    await test_session.refresh(character)

    assert character.name_ua is None
    assert character.details == []
    assert character.external == []
    assert character.spoiler_names == []
    assert character.article is None
    assert character.first_anime_appearance_id is None
    assert character.first_manga_appearance_id is None

    media_count = len(
        (
            await test_session.scalars(
                select(CharacterMedia).filter(
                    CharacterMedia.character_id == character.id
                )
            )
        ).all()
    )

    relations_count = len(
        (
            await test_session.scalars(
                select(CharacterRelation).filter(
                    CharacterRelation.character_id == character.id
                )
            )
        ).all()
    )

    assert media_count == 0
    assert relations_count == 0

    # Edit is stored as character edit
    edit = await test_session.scalar(
        select(CharacterEdit).filter(
            CharacterEdit.edit_id == response.json()["edit_id"]
        )
    )

    assert edit is not None
    assert edit.content_id == character.id

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_EDIT_CREATE
    assert log.user == create_test_user


async def test_edit_character_create_normalized_values(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
):
    response = await create_character_edit(
        client,
        get_test_token,
        {
            # Spaces are trimmed and duplicates are removed
            "spoiler_names": [" Ал ", "Ал", "Обладунок"],
            # Links are always sorted by text and url
            "external": [
                {"text": "wiki", "url": "https://b.example.com/"},
                {"text": "Forum", "url": "https://a.example.com/"},
            ],
            # All kinds of links to the same video look the same
            "media": [
                {"title": "Коротке", "url": "https://youtu.be/dQw4w9WgXcQ"},
            ],
            # Empty optional fields are not stored
            "details": [
                {
                    "key": "  Вік ",
                    "value": " 14 ",
                    "icon": None,
                    "extra_values": [],
                }
            ],
            # Empty note is not stored
            "first_anime_appearance": {
                "slug": ANIME_SLUG,
                "appearance_note": "   ",
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK

    after = response.json()["after"]

    assert after["spoiler_names"] == ["Ал", "Обладунок"]

    assert after["external"] == [
        {"text": "Forum", "url": "https://a.example.com/"},
        {"text": "wiki", "url": "https://b.example.com/"},
    ]

    assert after["media"] == [
        {"title": "Коротке", "url": VIDEO_URL, "spoiler": False},
    ]

    assert after["details"] == [
        {"key": "Вік", "value": "14", "spoiler": False},
    ]

    assert after["first_anime_appearance"] == {
        "slug": ANIME_SLUG,
        "appearance_note": None,
    }


async def test_edit_character_create_value_spoiler(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "extra_values": [
                        {"value": "15", "spoiler": False},
                        {"value": "20", "spoiler": True},
                    ],
                }
            ],
        },
    )

    assert response.status_code == status.HTTP_200_OK

    detail = response.json()["after"]["details"][0]

    # Only the hidden value keeps the spoiler, the detail itself is not hidden
    assert detail["spoiler"] is False

    assert detail["extra_values"] == [
        {"value": "15"},
        {"value": "20", "spoiler": True},
    ]


async def test_edit_character_create_single_field(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    # Old clients send only one field
    response = await create_character_edit(
        client,
        get_test_token,
        {"description_ua": "Молодший брат Едварда"},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["before"] == {"description_ua": None}

    assert response.json()["after"] == {
        "description_ua": "Молодший брат Едварда"
    }


async def test_edit_character_create_unchanged_fields_filtered(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    # Name in english is the same as the current one
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "name_en": "Alphonse Elric",
            "name_ua": "Альфонс",
            "details": [],
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["after"] == {"name_ua": "Альфонс"}


async def test_edit_character_create_empty_edit(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    # All values are the same as the current ones
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "name_en": "Alphonse Elric",
            "spoiler_names": [],
            "details": [],
            "relations": [],
            "article": None,
        },
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:empty_edit"


async def test_edit_character_create_empty_article(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    # Editor adds empty paragraph to the empty document
    response = await create_character_edit(
        client,
        get_test_token,
        {"article": [{"type": "p", "children": [{"text": ""}]}]},
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:empty_edit"


async def test_edit_character_create_bad_edit(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    bad_values = [
        # Unknown field
        {"name_bad": "Альфонс"},
        # Same key ignoring case
        {
            "details": [
                {"key": "Вік", "value": "14"},
                {"key": "вік", "value": "15"},
            ]
        },
        # Value can't lead both to the title and to the other website
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "url": "https://example.com/",
                    "content": {"content_type": "anime", "slug": ANIME_SLUG},
                }
            ]
        },
        # Same extra value twice
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "extra_values": [{"value": "15"}, {"value": "15"}],
                }
            ]
        },
        # Spoiler doesn't make the same extra value different
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "extra_values": [
                        {"value": "15"},
                        {"value": "15", "spoiler": True},
                    ],
                }
            ]
        },
        # Bad icon name
        {"details": [{"key": "Вік", "value": "14", "icon": "Bad Icon"}]},
        # Text can't consist of spaces only
        {"details": [{"key": "   ", "value": "14"}]},
        {"spoiler_names": ["   "]},
        # Same link twice
        {
            "external": [
                {"text": "Wiki", "url": "https://example.com/"},
                {"text": "Forum", "url": "https://example.com/"},
            ]
        },
        # Link to the other website only
        {"external": [{"text": "Wiki", "url": "/characters"}]},
        # Same video twice, even if links look different
        {
            "media": [
                {"title": "Перше", "url": VIDEO_URL},
                {"title": "Друге", "url": "https://youtu.be/dQw4w9WgXcQ"},
            ]
        },
        # Only uploaded images and videos can be added
        {"media": [{"title": "Фото", "url": "https://example.com/a.jpg"}]},
        {"media": [{"title": "   ", "url": VIDEO_URL}]},
        # Same relation twice
        {
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "брат",
                    "related_role": "брат",
                },
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "друг",
                    "related_role": "брат",
                },
            ]
        },
        # Relation without roles
        {"relations": [{"slug": BROTHER_SLUG}]},
        # Unknown node of the document
        {"article": [{"type": "bad", "children": [{"text": "Опис"}]}]},
        # Unsafe link in the document
        {
            "article": [
                {
                    "type": "p",
                    "children": [
                        {
                            "type": "a",
                            "url": "javascript:alert(1)",
                            "children": [{"text": "Посилання"}],
                        }
                    ],
                }
            ]
        },
    ]

    for after in bad_values:
        response = await create_character_edit(client, get_test_token, after)

        assert response.status_code == status.HTTP_400_BAD_REQUEST, after
        assert response.json()["code"] == "edit:bad_edit", after


async def test_edit_character_create_limits(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    details = []

    for index in range(constants.MAX_CHARACTER_DETAILS + 1):
        details.append({"key": f"Деталь {index}", "value": "Значення"})

    external = []

    for index in range(constants.MAX_CHARACTER_EXTERNAL_LINKS + 1):
        external.append(
            {"text": f"Сайт {index}", "url": f"https://{index}.example.com/"}
        )

    # Video ids are always 11 characters long
    media = []

    for index in range(constants.MAX_CHARACTER_EXTERNAL_MEDIA + 1):
        video_id = f"video{index:06d}"
        media.append(
            {
                "title": f"Відео {index}",
                "url": f"https://www.youtube.com/watch?v={video_id}",
            }
        )

    # Videos in gallery and description are counted together
    article = []

    for index in range(constants.MAX_CHARACTER_EXTERNAL_MEDIA):
        article.append(
            {
                "type": "video",
                "url": f"https://www.youtube.com/watch?v=video{index:06d}",
                "children": [{"text": ""}],
            }
        )

    article.append(
        {
            "type": "video",
            "url": "https://www.youtube.com/watch?v=extra000000",
            "children": [{"text": ""}],
        }
    )

    gallery_and_article = {
        "media": media[: constants.MAX_CHARACTER_EXTERNAL_MEDIA // 2],
        "article": article[constants.MAX_CHARACTER_EXTERNAL_MEDIA // 2 :],
    }

    bad_values = [
        {"details": details},
        {"external": external},
        {"media": media},
        {"article": article},
        gallery_and_article,
    ]

    for after in bad_values:
        response = await create_character_edit(client, get_test_token, after)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "edit:bad_edit"

    # Same video in gallery and description is counted once
    response = await create_character_edit(
        client,
        get_test_token,
        {
            "media": media[: constants.MAX_CHARACTER_EXTERNAL_MEDIA],
            "article": article[: constants.MAX_CHARACTER_EXTERNAL_MEDIA],
        },
    )

    assert response.status_code == status.HTTP_200_OK


async def test_edit_character_create_bad_relation(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    bad_slugs = [
        # Character can't be related to itself
        CHARACTER_SLUG,
        # Character doesn't exist
        "bad-character-000000",
    ]

    for slug in bad_slugs:
        response = await create_character_edit(
            client,
            get_test_token,
            {
                "relations": [
                    {
                        "slug": slug,
                        "character_role": "брат",
                        "related_role": "брат",
                    }
                ]
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "edit:bad_relation"


async def test_edit_character_create_bad_first_title(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
):
    bad_values = [
        # Character doesn't appear in this anime
        {"first_anime_appearance": {"slug": "bocchi-the-rock-9e172d"}},
        # Anime doesn't exist
        {"first_anime_appearance": {"slug": "bad-anime-000000"}},
        # Anime slug used as manga
        {"first_manga_appearance": {"slug": ANIME_SLUG}},
    ]

    for after in bad_values:
        response = await create_character_edit(client, get_test_token, after)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "edit:bad_first_title"


async def test_edit_character_create_bad_detail_content(
    client,
    aggregator_characters,
    aggregator_anime,
    create_test_user,
    get_test_token,
):
    bad_values = [
        # Title in the first value doesn't exist
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "content": {"content_type": "anime", "slug": "bad-anime"},
                }
            ]
        },
        # Title in the extra value doesn't exist
        {
            "details": [
                {
                    "key": "Вік",
                    "value": "14",
                    "extra_values": [
                        {
                            "value": "15",
                            "content": {
                                "content_type": "manga",
                                "slug": ANIME_SLUG,
                            },
                        }
                    ],
                }
            ]
        },
    ]

    for after in bad_values:
        response = await create_character_edit(client, get_test_token, after)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["code"] == "edit:bad_detail_content"


async def test_edit_character_create_auto(
    client,
    aggregator_characters,
    create_test_user_moderator,
    get_test_token,
    test_session,
):
    # Moderator can apply changes right away
    response = await request_create_edit(
        client,
        get_test_token,
        "character",
        CHARACTER_SLUG,
        {
            "auto": True,
            "after": {
                "name_ua": "Альфонс",
                "external": [
                    {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"}
                ],
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_ACCEPTED

    character = await test_session.scalar(
        select(Character).filter(Character.slug == CHARACTER_SLUG)
    )

    await test_session.refresh(character)

    assert character.name_ua == "Альфонс"
    assert character.needs_search_update is True

    assert character.external == [
        {"text": "Wiki", "url": "https://fma.fandom.com/wiki/Al"}
    ]

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_EDIT_ACCEPT_AUTO


async def test_edit_character_create_auto_bad_permission(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    # Regular user can't accept own edit
    response = await request_create_edit(
        client,
        get_test_token,
        "character",
        CHARACTER_SLUG,
        {"auto": True, "after": {"name_ua": "Альфонс"}},
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"
