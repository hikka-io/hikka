from sqlalchemy.ext.asyncio.session import AsyncSession
from async_asgi_testclient.testing import TestClient
from client_requests import request_create_article
from client_requests import request_update_article
from unittest.mock import AsyncMock, MagicMock
from client_requests import request_upload
from sqlalchemy import select, desc, func
from app.models.user.user import User
from app.models import Image, Article
from app.models import Log
from fastapi import status
from app import constants
from typing import Any


async def test_articles_update(
    client: TestClient,
    aggregator_anime: None,
    aggregator_anime_info: None,
    mock_s3_upload_file: MagicMock | AsyncMock,
    create_test_user: Any,
    get_test_token: Any,
    test_session: AsyncSession,
):
    with open("tests/data/upload/test.jpg", mode="rb") as file:
        response = await request_upload(
            client, "attachment", get_test_token, file
        )

        assert response.status_code == status.HTTP_200_OK
        assert "url" in response.json()

        original_attachment_url = response.json()["url"]

    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [
                {"text": "Lorem ipsum dor sit amet."},
                {
                    "type": "image_group",
                    "children": [
                        {
                            "type": "image",
                            "url": original_attachment_url,
                            "children": [],
                        }
                    ],
                },
            ],
            "title": "Interesting title",
            "tags": ["interesting", "tag"],
            "category": "news",
            "content": {
                "content_type": "anime",
                "slug": "fullmetal-alchemist-brotherhood-fc524a",
            },
            "draft": True,
            "trusted": False,
        },
    )

    # Make sure we got correct response code
    assert response.status_code == status.HTTP_200_OK

    article_slug = response.json()["slug"]

    # Here we check whether image has been attached to article
    article = await test_session.scalar(
        select(Article).filter(Article.slug == article_slug)
    )

    original_image = await test_session.scalar(
        select(Image).filter(
            Image.path
            == original_attachment_url.replace(constants.CDN_ENDPOINT, "")
        )
    )

    assert original_image.attachment_content_type == constants.CONTENT_ARTICLE
    assert original_image.attachment_content_id == article.id
    assert original_image.deletion_request is False

    with open("tests/data/upload/test.jpg", mode="rb") as file:
        response = await request_upload(
            client, "attachment", get_test_token, file
        )

        assert response.status_code == status.HTTP_200_OK
        assert "url" in response.json()

        updated_attachment_url = response.json()["url"]

    assert updated_attachment_url != original_attachment_url

    response = await request_update_article(
        client,
        article_slug,
        get_test_token,
        {
            "document": [
                {"text": "Amet sit dor ipsum lorem."},
                {
                    "type": "image_group",
                    "children": [
                        {
                            "type": "image",
                            "url": updated_attachment_url,
                            "children": [],
                        }
                    ],
                },
            ],
            "title": "Amazing title",
            "tags": ["wow", "tag"],
            "category": "news",
            "content": {
                "content_type": "anime",
                "slug": "bocchi-the-rock-9e172d",
            },
            "draft": False,
            "trusted": False,
        },
    )

    # Let's check status again
    assert response.status_code == status.HTTP_200_OK

    # Here we check updated and original images
    updated_image = await test_session.scalar(
        select(Image).filter(
            Image.path
            == updated_attachment_url.replace(constants.CDN_ENDPOINT, "")
        )
    )

    assert updated_image.attachment_content_type == constants.CONTENT_ARTICLE
    assert updated_image.attachment_content_id == article.id
    assert updated_image.deletion_request is False

    await test_session.refresh(original_image)

    assert original_image.attachment_content_type == None  # noqa: E711
    assert original_image.attachment_content_id == None  # noqa: E711
    assert original_image.deletion_request is True

    r_data = response.json()

    assert r_data["document"] == [
        {"text": "Amet sit dor ipsum lorem."},
        {
            "type": "image_group",
            "children": [
                {
                    "type": "image",
                    "url": updated_attachment_url,
                    "children": [],
                }
            ],
        },
    ]

    assert r_data["title"] == "Amazing title"
    assert r_data["content"]["slug"] == "bocchi-the-rock-9e172d"

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_ARTICLE_UPDATE
    assert log.user == create_test_user

    assert set(log.data["before"]["tags"]) != set(log.data["after"]["tags"])
    assert log.data["before"]["content_id"] != log.data["after"]["content_id"]
    assert log.data["before"]["title"] != log.data["after"]["title"]
    assert log.data["before"]["draft"] != log.data["after"]["draft"]
    assert log.data["before"]["document"] != log.data["after"]["document"]

    # Text in nested nodes counts towards 65536 characters limit
    article_args = {
        "document": [
            {
                "type": "p",
                "children": [{"text": "a" * 40000}, {"text": "b" * 25537}],
            }
        ],
        "title": "Amazing title",
        "tags": ["wow", "tag"],
        "category": "news",
        "content": None,
        "draft": False,
        "trusted": False,
    }

    response = await request_update_article(
        client, article_slug, get_test_token, article_args
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "system:validation_error"

    article_args["document"][0]["children"][1]["text"] = "b" * 25536

    response = await request_update_article(
        client, article_slug, get_test_token, article_args
    )

    assert response.status_code == status.HTTP_200_OK

    # Removed link is gone from response
    assert response.json()["content"] is None

    article_args["content"] = {
        "content_type": "anime",
        "slug": "bocchi-the-rock-9e172d",
    }

    response = await request_update_article(
        client, article_slug, get_test_token, article_args
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["content"]["slug"] == "bocchi-the-rock-9e172d"

    # Same link sent again isn't logged as a change
    logs_count = await test_session.scalar(select(func.count(Log.id)))

    response = await request_update_article(
        client, article_slug, get_test_token, article_args
    )

    assert response.status_code == status.HTTP_200_OK
    assert await test_session.scalar(select(func.count(Log.id))) == logs_count


async def test_articles_update_admin(
    client: TestClient,
    create_test_user_admin: User,
    create_dummy_user: User,
    get_test_token: Any,
    get_dummy_token: str,
    test_session: AsyncSession,
):
    response = await request_create_article(
        client,
        get_dummy_token,
        {
            "document": [{"text": "Lorem ipsum dor sit amet."}],
            "title": "Interesting title",
            "tags": ["interesting", "tag"],
            "category": "news",
            "content": None,
            "draft": True,
            "trusted": False,
        },
    )

    # Make sure we got correct response code
    assert response.status_code == status.HTTP_200_OK

    article_slug = response.json()["slug"]

    response = await request_update_article(
        client,
        article_slug,
        get_test_token,
        {
            "document": [{"text": "Amet sit dor ipsum lorem."}],
            "title": "Amazing title",
            "tags": ["wow", "tag"],
            "category": "news",
            "content": None,
            "draft": False,
            "trusted": False,
        },
    )

    # Let's check status again
    assert response.status_code == status.HTTP_200_OK

    # Check log
    log = await test_session.scalar(select(Log).order_by(desc(Log.created)))
    assert log.log_type == constants.LOG_ARTICLE_UPDATE
    assert log.user == create_test_user_admin
