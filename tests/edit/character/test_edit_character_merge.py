from client_requests import request_create_edit
from client_requests import request_accept_edit
from sqlalchemy import select
from fastapi import status

from app.models import (
    CharacterRelation,
    CharacterMedia,
    Character,
)


CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"
MUSTANG_SLUG = "roy-mustang-0dfa24"
FIRST_VIDEO = "https://www.youtube.com/watch?v=video000001"
SECOND_VIDEO = "https://www.youtube.com/watch?v=video000002"
THIRD_VIDEO = "https://www.youtube.com/watch?v=video000003"


def paragraph(text):
    return {"type": "p", "children": [{"text": text}]}


def heading(text):
    return {"type": "h3", "children": [{"text": text}]}


async def create_character_edit(client, token, values):
    return await request_create_edit(
        client,
        token,
        "character",
        CHARACTER_SLUG,
        values,
    )


async def create_pending_edit(client, token, after, base=None):
    """Create edit and return its id"""

    values = {"after": after}

    if base is not None:
        values["base"] = base

    response = await create_character_edit(client, token, values)

    assert response.status_code == status.HTTP_200_OK

    return response.json()["edit_id"]


async def fill_sheet(client, token, after):
    """Apply values to the character right away"""

    response = await create_character_edit(
        client, token, {"after": after, "auto": True}
    )

    assert response.status_code == status.HTTP_200_OK


async def accept(client, token, edit_id):
    response = await request_accept_edit(client, token, edit_id)

    assert response.status_code == status.HTTP_200_OK

    return response


async def get_character(test_session):
    character = await test_session.scalar(
        select(Character).filter(Character.slug == CHARACTER_SLUG)
    )

    await test_session.refresh(character)

    return character


async def test_edit_character_merge_different_fields(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    # Two users change different fields at the same time
    first_edit_id = await create_pending_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    second_edit_id = await create_pending_edit(
        client, get_dummy_token, {"synonyms": ["Ал"]}
    )

    await accept(client, moderator_token, first_edit_id)
    await accept(client, moderator_token, second_edit_id)

    # Both changes are kept
    character = await get_character(test_session)

    assert character.name_ua == "Альфонс"
    assert character.synonyms == ["Ал"]


async def test_edit_character_merge_same_field(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    first_edit_id = await create_pending_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    second_edit_id = await create_pending_edit(
        client, get_dummy_token, {"name_ua": "Ал"}
    )

    await accept(client, moderator_token, first_edit_id)
    response = await accept(client, moderator_token, second_edit_id)

    # Edit accepted last wins
    character = await get_character(test_session)
    assert character.name_ua == "Ал"

    # Final edit shows what was actually replaced
    assert response.json()["before"] == {"name_ua": "Альфонс"}
    assert response.json()["after"] == {"name_ua": "Ал"}


async def test_edit_character_merge_details(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    age = {"key": "Вік", "value": "14"}
    eyes = {"key": "Очі", "value": "Золоті"}
    hair = {"key": "Волосся", "value": "Світле"}

    await fill_sheet(client, get_test_token, {"details": [age, eyes, hair]})

    # First user changes age and removes eyes
    first_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"details": [{"key": "Вік", "value": "15"}, hair]},
    )

    # Second user adds height and doesn't touch the rest
    second_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"details": [age, eyes, hair, {"key": "Зріст", "value": "140"}]},
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    character = await get_character(test_session)

    # Eyes stay removed, age keeps the new value, height is added
    assert character.details == [
        {"key": "Вік", "value": "15", "spoiler": False},
        {"key": "Волосся", "value": "Світле", "spoiler": False},
        {"key": "Зріст", "value": "140", "spoiler": False},
    ]


async def test_edit_character_merge_details_same_key(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    await fill_sheet(
        client, get_test_token, {"details": [{"key": "Вік", "value": "14"}]}
    )

    # Keys are compared ignoring case
    first_edit_id = await create_pending_edit(
        client, get_dummy_token, {"details": [{"key": "Вік", "value": "15"}]}
    )

    second_edit_id = await create_pending_edit(
        client, get_dummy_token, {"details": [{"key": "вік", "value": "16"}]}
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    character = await get_character(test_session)

    assert character.details == [
        {"key": "вік", "value": "16", "spoiler": False},
    ]


async def test_edit_character_merge_media_order(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    first = {"title": "Перше", "url": FIRST_VIDEO}
    second = {"title": "Друге", "url": SECOND_VIDEO}
    third = {"title": "Третє", "url": THIRD_VIDEO}

    await fill_sheet(client, get_test_token, {"media": [first, second]})

    # First user only changes the order
    first_edit_id = await create_pending_edit(
        client, get_dummy_token, {"media": [second, first]}
    )

    # Second user adds one more video to the end
    second_edit_id = await create_pending_edit(
        client, get_dummy_token, {"media": [first, second, third]}
    )

    await accept(client, get_test_token, second_edit_id)
    await accept(client, get_test_token, first_edit_id)

    character = await get_character(test_session)

    result = await test_session.scalars(
        select(CharacterMedia)
        .filter(CharacterMedia.character_id == character.id)
        .order_by(CharacterMedia.position)
        .execution_options(populate_existing=True)
    )

    urls = [entry.external_url for entry in result]

    # Author's order is followed, other items go after
    assert urls == [SECOND_VIDEO, FIRST_VIDEO, THIRD_VIDEO]


async def test_edit_character_merge_relations(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    first_edit_id = await create_pending_edit(
        client,
        get_test_token,
        {
            "relations": [
                {
                    "slug": BROTHER_SLUG,
                    "character_role": "брат",
                    "related_role": "брат",
                }
            ]
        },
    )

    second_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {
            "relations": [
                {
                    "slug": MUSTANG_SLUG,
                    "character_role": "союзник",
                    "related_role": "полковник",
                }
            ]
        },
    )

    await accept(client, moderator_token, first_edit_id)
    await accept(client, moderator_token, second_edit_id)

    character = await get_character(test_session)

    result = await test_session.scalars(
        select(CharacterRelation)
        .filter(CharacterRelation.character_id == character.id)
        .order_by(CharacterRelation.position)
        .execution_options(populate_existing=True)
    )

    roles = [entry.related_role for entry in result]

    # Both relations are added
    assert roles == ["брат", "полковник"]


async def test_edit_character_merge_article_different_blocks(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    base = [heading("Історія"), paragraph("Перший"), paragraph("Другий")]

    await fill_sheet(client, get_test_token, {"article": base})

    # Each user changes own block
    first_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [base[0], paragraph("Перший змінений"), base[2]]},
    )

    second_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [base[0], base[1], paragraph("Другий змінений")]},
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    character = await get_character(test_session)

    assert character.article == [
        heading("Історія"),
        paragraph("Перший змінений"),
        paragraph("Другий змінений"),
    ]


async def test_edit_character_merge_article_same_block(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    base = [heading("Історія"), paragraph("Перший")]

    await fill_sheet(client, get_test_token, {"article": base})

    first_edit_id = await create_pending_edit(
        client, get_dummy_token, {"article": [base[0], paragraph("Версія А")]}
    )

    second_edit_id = await create_pending_edit(
        client, get_dummy_token, {"article": [base[0], paragraph("Версія Б")]}
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    # Block changed by the edit accepted last wins
    character = await get_character(test_session)
    assert character.article == [heading("Історія"), paragraph("Версія Б")]


async def test_edit_character_merge_article_remove_and_add(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    base = [paragraph("Перший"), paragraph("Другий"), paragraph("Третій")]

    await fill_sheet(client, get_test_token, {"article": base})

    # First user removes the first block
    first_edit_id = await create_pending_edit(
        client, get_dummy_token, {"article": [base[1], base[2]]}
    )

    # Second user adds a block after the second one
    second_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [base[0], base[1], paragraph("Новий"), base[2]]},
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    character = await get_character(test_session)

    assert character.article == [
        paragraph("Другий"),
        paragraph("Новий"),
        paragraph("Третій"),
    ]


async def test_edit_character_merge_article_add_same_place(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    base = [paragraph("Перший"), paragraph("Другий")]

    await fill_sheet(client, get_test_token, {"article": base})

    # Both users add a block at the same place
    first_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [base[0], paragraph("Від А"), base[1]]},
    )

    second_edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [base[0], paragraph("Від Б"), base[1]]},
    )

    await accept(client, get_test_token, first_edit_id)
    await accept(client, get_test_token, second_edit_id)

    # Both blocks stay, the one accepted earlier goes first
    character = await get_character(test_session)

    assert character.article == [
        paragraph("Перший"),
        paragraph("Від А"),
        paragraph("Від Б"),
        paragraph("Другий"),
    ]


async def test_edit_character_merge_first_article_over_legacy(
    client,
    aggregator_characters,
    create_test_user_moderator,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    # Character has only the old markdown description
    await fill_sheet(
        client, get_test_token, {"description_ua": "Молодший брат"}
    )

    # Form converts markdown to the document and sends it as base
    legacy = [paragraph("Молодший брат")]

    edit_id = await create_pending_edit(
        client,
        get_dummy_token,
        {"article": [legacy[0], paragraph("Носить обладунок")]},
        base={"article": legacy},
    )

    await accept(client, get_test_token, edit_id)

    character = await get_character(test_session)

    assert character.description_ua == "Молодший брат"

    assert character.article == [
        paragraph("Молодший брат"),
        paragraph("Носить обладунок"),
    ]


async def test_edit_character_merge_client_base(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    # Second user opens the form before the first edit is accepted
    form_values = {"name_ua": None, "synonyms": []}

    first_edit_id = await create_pending_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    await accept(client, moderator_token, first_edit_id)

    # Form sends all values, only synonyms were changed
    response = await create_character_edit(
        client,
        get_dummy_token,
        {
            "after": {"name_ua": None, "synonyms": ["Ал"]},
            "base": form_values,
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["after"] == {"synonyms": ["Ал"]}

    await accept(client, moderator_token, response.json()["edit_id"])

    # Name from the first edit is not reverted
    character = await get_character(test_session)

    assert character.name_ua == "Альфонс"
    assert character.synonyms == ["Ал"]


async def test_edit_character_merge_without_client_base(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    first_edit_id = await create_pending_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    await accept(client, moderator_token, first_edit_id)

    # Without base the current character is the base, so empty name is a change
    response = await create_character_edit(
        client,
        get_dummy_token,
        {"after": {"name_ua": None, "synonyms": ["Ал"]}},
    )

    assert response.status_code == status.HTTP_200_OK

    assert response.json()["after"] == {
        "name_ua": None,
        "synonyms": ["Ал"],
    }
