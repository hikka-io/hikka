from client_requests import request_create_edit
from client_requests import request_update_edit
from sqlalchemy import select, desc
from fastapi import status
from app import constants

from app.models import (
    Character,
    Edit,
    Log,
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


async def get_edit(test_session, edit_id):
    edit = await test_session.scalar(
        select(Edit).filter(Edit.edit_id == edit_id)
    )

    await test_session.refresh(edit)

    return edit


async def test_edit_character_update(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс", "synonyms": ["Ал"]}
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # Author replaces proposed values
    response = await request_update_edit(
        client,
        get_test_token,
        edit_id,
        {
            "description": "Виправив імʼя",
            "after": {"name_ua": "Альфонс Елрік", "synonyms": []},
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_PENDING
    assert response.json()["description"] == "Виправив імʼя"

    # Synonyms are back to the original value, so they are not a change
    assert response.json()["before"] == {"name_ua": None}
    assert response.json()["after"] == {"name_ua": "Альфонс Елрік"}

    # Character isn't changed
    character = await get_character(test_session)

    assert character.name_ua is None
    assert character.synonyms == []

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_EDIT_UPDATE
    assert log.user == create_test_user


async def test_edit_character_update_keeps_stored_base(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    moderator_token,
    test_session,
):
    response = await create_character_edit(
        client, get_dummy_token, {"name_ua": "Альфонс", "synonyms": ["Ал"]}
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # Moderator changes synonyms while edit is pending
    response = await request_create_edit(
        client,
        moderator_token,
        "character",
        CHARACTER_SLUG,
        {"after": {"synonyms": ["Брат"]}, "auto": True},
    )

    assert response.status_code == status.HTTP_200_OK

    # Author sends the whole form again, synonyms as they were at the start
    response = await request_update_edit(
        client,
        get_dummy_token,
        edit_id,
        {"after": {"name_ua": "Альфонс Елрік", "synonyms": []}},
    )

    assert response.status_code == status.HTTP_200_OK

    # Edit is still compared with values its author has started from
    assert response.json()["before"] == {"name_ua": None}
    assert response.json()["after"] == {"name_ua": "Альфонс Елрік"}

    character = await get_character(test_session)
    assert character.synonyms == ["Брат"]


async def test_edit_character_update_other_edit_untouched(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    # Two users have pending edits for the same character
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK
    first_edit_id = response.json()["edit_id"]

    response = await create_character_edit(
        client,
        get_dummy_token,
        {"details": [{"key": "Вік", "value": "14"}]},
    )

    assert response.status_code == status.HTTP_200_OK
    second_edit_id = response.json()["edit_id"]

    # First user updates own edit
    response = await request_update_edit(
        client,
        get_test_token,
        first_edit_id,
        {"after": {"name_ua": "Ал"}},
    )

    assert response.status_code == status.HTTP_200_OK

    # Edit of the other user stays the same
    edit = await get_edit(test_session, second_edit_id)

    assert edit.status == constants.EDIT_PENDING
    assert edit.before == {"details": []}

    assert edit.after == {
        "details": [{"key": "Вік", "value": "14", "spoiler": False}]
    }


async def test_edit_character_update_empty_edit(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK

    # Author reverts own change
    response = await request_update_edit(
        client,
        get_test_token,
        response.json()["edit_id"],
        {"after": {"name_ua": None}},
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:empty_edit"


async def test_edit_character_update_bad_values(
    client,
    aggregator_characters,
    create_test_user,
    get_test_token,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK
    edit_id = response.json()["edit_id"]

    # Same checks as on create
    response = await request_update_edit(
        client,
        get_test_token,
        edit_id,
        {
            "after": {
                "relations": [
                    {
                        "slug": CHARACTER_SLUG,
                        "character_role": "брат",
                        "related_role": "брат",
                    }
                ]
            }
        },
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:bad_relation"

    response = await request_update_edit(
        client,
        get_test_token,
        edit_id,
        {"after": {"details": [{"key": "   ", "value": "14"}]}},
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "edit:bad_edit"


async def test_edit_character_update_bad_author(
    client,
    aggregator_characters,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK

    # Other user can't update the edit
    response = await request_update_edit(
        client,
        get_dummy_token,
        response.json()["edit_id"],
        {"after": {"name_ua": "Ал"}},
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"


async def test_edit_character_update_moderator_auto(
    client,
    aggregator_characters,
    aggregator_fma_characters,
    create_test_user,
    get_test_token,
    moderator_token,
    test_session,
):
    response = await create_character_edit(
        client, get_test_token, {"name_ua": "Альфонс"}
    )

    assert response.status_code == status.HTTP_200_OK

    # Moderator fixes the edit and accepts it at once
    response = await request_update_edit(
        client,
        moderator_token,
        response.json()["edit_id"],
        {
            "auto": True,
            "after": {
                "name_ua": "Альфонс Елрік",
                "relations": [
                    {
                        "slug": BROTHER_SLUG,
                        "character_role": "брат",
                        "related_role": "брат",
                    }
                ],
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_ACCEPTED
    assert response.json()["moderator"]["username"] == "moderator"

    character = await get_character(test_session)
    assert character.name_ua == "Альфонс Елрік"

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_EDIT_UPDATE_ACCEPT_AUTO
