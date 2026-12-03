from client_requests import request_create_collection
from client_requests import request_update_collection
from sqlalchemy import select, desc
from datetime import timedelta
from app.utils import utcnow
from app.models import Log
from fastapi import status
from app import constants


async def test_collections_update(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await request_create_collection(
        client,
        get_test_token,
        {
            "title": "Test collection",
            "tags": ["romance", "comedy"],
            "content_type": "anime",
            "description": "Description",
            "labels_order": ["Good", "Great"],
            "visibility": constants.COLLECTION_PUBLIC,
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "fullmetal-alchemist-brotherhood-fc524a",
                    "comment": None,
                    "label": "Good",
                    "order": 1,
                },
                {
                    "slug": "bocchi-the-rock-9e172d",
                    "comment": "Author comment",
                    "label": "Great",
                    "order": 2,
                },
            ],
        },
    )

    # Make sure we got correct response code
    assert response.status_code == status.HTTP_200_OK

    collection_reference = response.json()["reference"]

    response = await request_update_collection(
        client,
        collection_reference,
        get_test_token,
        {
            "title": "Test collection 2",
            "tags": ["comedy", "romance"],
            "content_type": "anime",
            "description": "Description 2",
            "labels_order": ["Great", "Good"],
            "visibility": constants.COLLECTION_UNLISTED,
            "spoiler": True,
            "nsfw": True,
            "content": [
                {
                    "slug": "bocchi-the-rock-9e172d",
                    "comment": "Author comment",
                    "label": "Great",
                    "order": 1,
                },
                {
                    "slug": "fullmetal-alchemist-brotherhood-fc524a",
                    "comment": None,
                    "label": "Good",
                    "order": 2,
                },
            ],
        },
    )

    assert response.status_code == status.HTTP_200_OK

    assert response.json()["title"] == "Test collection 2"
    assert response.json()["tags"] == ["comedy", "romance"]
    assert response.json()["description"] == "Description 2"
    assert response.json()["labels_order"] == ["Great", "Good"]
    assert response.json()["visibility"] == "unlisted"
    assert response.json()["spoiler"] is True
    assert response.json()["nsfw"] is True

    assert (
        response.json()["collection"][0]["content"]["slug"]
        == "bocchi-the-rock-9e172d"
    )

    assert (
        response.json()["collection"][1]["content"]["slug"]
        == "fullmetal-alchemist-brotherhood-fc524a"
    )

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_COLLECTION_UPDATE
    assert log.user == create_test_user

    assert log.data["old_collection"]["title"] == "Test collection"
    assert log.data["old_collection"]["description"] == "Description"
    assert log.data["updated_collection"]["title"] == "Test collection 2"
    assert log.data["updated_collection"]["description"] == "Description 2"

    assert log.data["old_collection"]["content"][0]["label"] == "Good"
    assert log.data["updated_collection"]["content"][0]["label"] == "Great"

    assert log.data["old_collection"]["content"][1]["label"] == "Great"
    assert log.data["updated_collection"]["content"][1]["label"] == "Good"


async def test_collections_update_rate_limit(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await request_create_collection(
        client,
        get_test_token,
        {
            "title": "Test collection",
            "tags": ["romance", "comedy"],
            "content_type": "anime",
            "description": "Description",
            "labels_order": [],
            "visibility": constants.COLLECTION_PUBLIC,
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "bocchi-the-rock-9e172d",
                    "comment": None,
                    "label": None,
                    "order": 1,
                },
            ],
        },
    )

    assert response.status_code == status.HTTP_200_OK

    collection_reference = response.json()["reference"]

    # User already made 1000 collection updates within an hour
    test_session.add_all(
        [
            Log(
                log_type=constants.LOG_COLLECTION_UPDATE,
                user_id=create_test_user.id,
                created=utcnow() - timedelta(minutes=30),
                data={},
            )
            for _ in range(1000)
        ]
    )

    await test_session.commit()

    response = await request_update_collection(
        client,
        collection_reference,
        get_test_token,
        {
            "title": "Test collection 2",
            "tags": ["romance", "comedy"],
            "content_type": "anime",
            "description": "Description",
            "labels_order": [],
            "visibility": constants.COLLECTION_PUBLIC,
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "bocchi-the-rock-9e172d",
                    "comment": None,
                    "label": None,
                    "order": 1,
                },
            ],
        },
    )

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert response.json()["code"] == "system:rate_limit"
