from client_requests import request_create_collection
from client_requests import request_create_article
from app.sync.feed import generate_feed_session
from client_requests.feed import request_feed
from fastapi import status
from app import constants


async def test_feed_collection_content_types(
    client,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_people,
    create_test_user,
    get_test_token,
    test_session,
):
    # Create anime collection
    await request_create_collection(
        client,
        get_test_token,
        {
            "visibility": constants.COLLECTION_PUBLIC,
            "description": "Description",
            "title": "Anime collection",
            "content_type": "anime",
            "labels_order": [],
            "tags": ["test"],
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "fullmetal-alchemist-brotherhood-fc524a",
                    "comment": None,
                    "label": None,
                    "order": 1,
                }
            ],
        },
    )

    # Create person collection
    await request_create_collection(
        client,
        get_test_token,
        {
            "visibility": constants.COLLECTION_PUBLIC,
            "title": "People collection",
            "description": "Description",
            "content_type": "person",
            "labels_order": [],
            "tags": ["test"],
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "justin-cook-77f1b3",
                    "comment": None,
                    "label": None,
                    "order": 1,
                }
            ],
        },
    )

    # Create article for a good measure
    await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Article text"}],
            "title": "News article",
            "category": "news",
            "tags": ["test"],
            "content": {
                "slug": "fullmetal-alchemist-brotherhood-fc524a",
                "content_type": "anime",
            },
            "draft": False,
        },
    )

    await generate_feed_session(test_session)

    # Filter collections to anime only, article should be there
    response = await request_feed(
        client,
        {"collection_content_types": ["anime"]},
        get_test_token,
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 2  # 1 anime collection + 1 article

    # Filter collections to person only
    response = await request_feed(
        client,
        {"collection_content_types": ["person"]},
        get_test_token,
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 2  # 1 person collection + 1 article

    # Filter collections to character with no results, article stays
    response = await request_feed(
        client,
        {"collection_content_types": ["character"]},
        get_test_token,
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 1  # only article

    # Empty list hides collections like other sections
    response = await request_feed(
        client,
        {"collection_content_types": []},
        get_test_token,
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 1  # only article
