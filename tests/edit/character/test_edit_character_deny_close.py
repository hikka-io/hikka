from client_requests import request_create_edit
from client_requests import request_close_edit
from client_requests import request_deny_edit
from sqlalchemy import select
from fastapi import status
from app import constants

from app.models import (
    CharacterRelation,
    Character,
)


CHARACTER_SLUG = "alphonse-elric-e3622e"
BROTHER_SLUG = "edward-elric-3a3963"


async def create_character_edit(client, token, after, auto=False):
    return await request_create_edit(
        client,
        token,
        "character",
        CHARACTER_SLUG,
        {"after": after, "auto": auto},
    )


async def get_character(test_session):
    character = await test_session.scalar(
        select(Character).filter(Character.slug == CHARACTER_SLUG)
    )

    await test_session.refresh(character)

    return character


async def test_edit_character_deny(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user,
    get_test_token,
    moderator_user,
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

    # Deny edit
    response = await request_deny_edit(
        client, moderator_token, response.json()["edit_id"]
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_DENIED
    assert response.json()["moderator"]["username"] == "moderator"

    # Changes are kept for history
    assert response.json()["before"]["name_ua"] is None
    assert response.json()["after"]["name_ua"] == "Альфонс"
    assert response.json()["after"]["relations"][0]["slug"] == BROTHER_SLUG

    # Character stays the same
    character = await get_character(test_session)
    assert character.name_ua is None

    relations = await test_session.scalars(
        select(CharacterRelation).filter(
            CharacterRelation.character_id == character.id
        )
    )

    assert relations.all() == []


async def test_edit_character_close(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await create_character_edit(
        client,
        get_test_token,
        {"details": [{"key": "Вік", "value": "14"}]},
    )

    assert response.status_code == status.HTTP_200_OK

    # Author closes own edit
    response = await request_close_edit(
        client, get_test_token, response.json()["edit_id"]
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_CLOSED
    assert response.json()["before"] == {"details": []}

    assert response.json()["after"] == {
        "details": [{"key": "Вік", "value": "14", "spoiler": False}]
    }

    character = await get_character(test_session)
    assert character.details == []


async def test_edit_character_deny_frozen_against_current(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
):
    # Author proposes two changes
    response = await create_character_edit(
        client,
        get_dummy_token,
        {"name_ua": "Альфонс", "synonyms": ["Ал"]},
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # One of them is applied by the other edit
    response = await request_create_edit(
        client,
        moderator_token,
        "character",
        CHARACTER_SLUG,
        {"after": {"name_ua": "Альфонс"}, "auto": True},
    )

    assert response.status_code == status.HTTP_200_OK

    # History shows only what this edit would change now
    response = await request_deny_edit(client, moderator_token, edit_id)

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["before"] == {"synonyms": []}
    assert response.json()["after"] == {"synonyms": ["Ал"]}


async def test_edit_character_close_already_applied(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
    moderator_token,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # Same change is applied by the other edit
    response = await request_create_edit(
        client,
        moderator_token,
        "character",
        CHARACTER_SLUG,
        {"after": {"name_ua": "Альфонс"}, "auto": True},
    )

    assert response.status_code == status.HTTP_200_OK

    # Nothing would change now, so proposal is kept as it was
    response = await request_close_edit(client, get_test_token, edit_id)

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["before"] == {"name_ua": None}
    assert response.json()["after"] == {"name_ua": "Альфонс"}


async def test_edit_character_deny_bad_permission(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK

    # Regular user can't deny edits
    response = await request_deny_edit(
        client, get_test_token, response.json()["edit_id"]
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"
