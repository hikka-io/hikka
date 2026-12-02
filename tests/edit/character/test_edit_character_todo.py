from client_requests import request_todo_character_list
from client_requests import request_create_edit
from fastapi import status


CHARACTER_SLUG = "alphonse-elric-e3622e"


async def get_todo_slugs(client):
    response = await request_todo_character_list(
        client,
        {
            "content_type": "anime",
            "content_slug": "fullmetal-alchemist-brotherhood-fc524a",
            "description_ua": True,
            "size": 100,
        },
    )

    assert response.status_code == status.HTTP_200_OK

    slugs = []

    for entry in response.json()["list"]:
        slugs.append(entry["item"]["slug"])

    return slugs, response.json()["list"]


async def test_edit_character_todo_article(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_moderator,
    get_test_token,
):
    # Character has no description at all
    slugs, _ = await get_todo_slugs(client)
    assert CHARACTER_SLUG in slugs

    # Description is added only as the document
    response = await request_create_edit(
        client,
        get_test_token,
        "character",
        CHARACTER_SLUG,
        {
            "auto": True,
            "after": {
                "article": [{"type": "p", "children": [{"text": "Опис"}]}],
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK

    # Character doesn't need description anymore
    slugs, _ = await get_todo_slugs(client)
    assert CHARACTER_SLUG not in slugs


async def test_edit_character_todo_issues(
    client,
    aggregator_characters,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_moderator,
    get_test_token,
):
    # Name is still missing, description is added as the document
    response = await request_create_edit(
        client,
        get_test_token,
        "character",
        CHARACTER_SLUG,
        {
            "auto": True,
            "after": {
                "article": [{"type": "p", "children": [{"text": "Опис"}]}],
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_todo_character_list(
        client,
        {
            "content_type": "anime",
            "content_slug": "fullmetal-alchemist-brotherhood-fc524a",
            "name_ua": True,
            "size": 100,
        },
    )

    assert response.status_code == status.HTTP_200_OK

    issues = None

    for entry in response.json()["list"]:
        if entry["item"]["slug"] == CHARACTER_SLUG:
            issues = entry["issues"]

    assert issues is not None
    assert issues["name_ua_absent"] is True
    assert issues["description_ua_absent"] is False
