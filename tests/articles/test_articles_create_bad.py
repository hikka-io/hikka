from client_requests import request_create_article
from datetime import timedelta
from app.utils import utcnow
from fastapi import status
from app.models import Log
from app import constants


async def test_articles_create_bad_category(
    client,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Lorem ipsum dor sit amet."}],
            "title": "Interesting title",
            "tags": ["interesting", "tag"],
            "category": "system",
            "content": None,
            "draft": False,
            "trusted": False,
        },
    )

    # Now check error
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "articles:bad_category"


async def test_articles_create_bad_trusted(
    client,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Lorem ipsum dor sit amet."}],
            "title": "Interesting title",
            "tags": ["interesting", "tag"],
            "category": "news",
            "content": None,
            "draft": False,
            "trusted": True,
        },
    )

    # Now check error
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "articles:not_trusted"


async def test_articles_create_rate_limit(
    client,
    create_test_user,
    get_test_token,
    test_session,
):
    now = utcnow()

    # Article from two hours ago is outside of the hourly limit
    old_log = Log(
        log_type=constants.LOG_ARTICLE_CREATE,
        user_id=create_test_user.id,
        created=now - timedelta(hours=2),
        data={},
    )

    recent_logs = [
        Log(
            log_type=constants.LOG_ARTICLE_CREATE,
            user_id=create_test_user.id,
            created=now - timedelta(minutes=30),
            data={},
        )
        for _ in range(9)
    ]

    test_session.add_all([old_log, *recent_logs])
    await test_session.commit()

    # Tenth article within an hour is still allowed
    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Lorem ipsum dor sit amet."}],
            "title": "Interesting title",
            "tags": ["interesting", "tag"],
            "category": "news",
            "content": None,
            "draft": False,
            "trusted": False,
        },
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Lorem ipsum dor sit amet."}],
            "title": "Another title",
            "tags": ["interesting", "tag"],
            "category": "news",
            "content": None,
            "draft": False,
            "trusted": False,
        },
    )

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert response.json()["code"] == "system:rate_limit"
