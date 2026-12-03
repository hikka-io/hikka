from client_requests import request_create_collection
from fastapi import status
from app import constants


async def test_collections_create_bad_order_not_consecutive(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
    test_session,
):
    collection = {
        "title": "Test collection",
        "tags": ["romance", "comedy"],
        "content_type": "anime",
        "description": "Description",
        "visibility": constants.COLLECTION_PUBLIC,
        "labels_order": [],
        "spoiler": False,
        "nsfw": False,
        "content": [
            {
                "slug": "fullmetal-alchemist-brotherhood-fc524a",
                "comment": None,
                "label": None,
                "order": 1,
            },
            {
                "slug": "bocchi-the-rock-9e172d",
                "comment": "Author comment",
                "label": None,
                "order": 3,
            },
        ],
    }

    response = await request_create_collection(
        client, get_test_token, collection
    )

    # Make sure we got correct response code
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "collections:bad_order_not_consecutive"

    # Anonymous request is refused before its content is checked
    response = await client.post("/collections/create", json=collection)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "auth:missing_token"

    # Order beyond collection size limit is refused by validation
    collection["content"][1]["order"] = 1_000_000_000

    response = await request_create_collection(
        client, get_test_token, collection
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "system:validation_error"
