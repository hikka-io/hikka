from app.sync.ranking.articles import recalculate_article_stats
from client_requests import request_create_article
from app.models import UserArticleStats
from sqlalchemy import select
from fastapi import status


async def test_article_stats(
    client, create_test_user, get_test_token, test_session
):
    response = await request_create_article(
        client,
        get_test_token,
        {
            "document": [{"text": "Article text"}],
            "title": "News article",
            "category": "news",
            "tags": [],
            "content": None,
            "draft": False,
        },
    )

    assert response.status_code == status.HTTP_200_OK

    await recalculate_article_stats(test_session)

    # Value kept in session matches integer column
    # so next run doesn't rewrite unchanged score
    stats = await test_session.scalar(select(UserArticleStats))
    assert stats.author_score == 3
