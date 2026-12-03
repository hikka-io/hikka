from client_requests import request_delete_collection
from client_requests import request_create_collection
from client_requests import request_update_collection
from client_requests import request_comments_latest
from client_requests import request_comments_thread
from client_requests import request_comments_write
from fastapi import status
from app import constants


async def test_comments_write(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    create_dummy_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    # First we create private collection
    slugs = [
        "fullmetal-alchemist-brotherhood-fc524a",
        "bocchi-the-rock-9e172d",
        "kaguya-sama-wa-kokurasetai-tensai-tachi-no-renai-zunousen-a3ac07",
        "kaguya-sama-wa-kokurasetai-tensai-tachi-no-renai-zunousen-73a73c",
        "kaguya-sama-wa-kokurasetai-ultra-romantic-fcd761",
        "kimi-no-na-wa-945779",
        "oshi-no-ko-421060",
        "steinsgate-f29797",
    ]

    response = await request_create_collection(
        client,
        get_test_token,
        {
            "tags": [],
            "title": "Test collection",
            "description": "Description",
            "content_type": "anime",
            "visibility": constants.COLLECTION_PRIVATE,
            "labels_order": [],
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "order": index + 1,
                    "comment": None,
                    "label": None,
                    "slug": slug,
                }
                for index, slug in enumerate(slugs)
            ],
        },
    )

    collection_reference = response.json()["reference"]

    # Then write comment for private collection
    response = await request_comments_write(
        client, get_test_token, "collection", collection_reference, "Comment"
    )

    comment_reference = response.json()["reference"]

    # Only collection owner can read its comment threads
    response = await request_comments_thread(
        client, comment_reference, get_test_token
    )

    assert response.status_code == status.HTTP_200_OK

    for token in [get_dummy_token, None]:
        response = await request_comments_thread(
            client, comment_reference, token
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["code"] == "comment:not_found"

    # And get list of latest comment
    response = await request_comments_latest(client)
    assert len(response.json()) == 0

    # Make collection public
    response = await request_update_collection(
        client,
        collection_reference,
        get_test_token,
        {
            "tags": [],
            "title": "Test collection",
            "description": "Description",
            "content_type": "anime",
            "visibility": constants.COLLECTION_PUBLIC,
            "labels_order": [],
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "order": index + 1,
                    "comment": None,
                    "label": None,
                    "slug": slug,
                }
                for index, slug in enumerate(slugs)
            ],
        },
    )

    # Now there should be comment we wrote before
    response = await request_comments_latest(client)
    assert len(response.json()) == 1

    # And its thread is readable by anyone
    response = await request_comments_thread(client, comment_reference)
    assert response.status_code == status.HTTP_200_OK

    # Comments of deleted collection can't be read even by its owner
    await request_delete_collection(
        client, collection_reference, get_test_token
    )

    response = await request_comments_thread(
        client, comment_reference, get_test_token
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["code"] == "comment:not_found"
