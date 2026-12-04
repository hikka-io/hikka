from client_requests import request_watch_add
from app.sync.score import update_scores
from sqlalchemy import select
from app.models import Anime
from fastapi import status


async def test_scores_reset(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
    test_session,
):
    # Job skips content type without any scores at all
    response = await request_watch_add(
        client,
        "bocchi-the-rock-9e172d",
        get_test_token,
        {"status": "watching", "episodes": 3, "score": 8},
    )

    assert response.status_code == status.HTTP_200_OK

    # Title which had all its scores removed still holds old values
    anime = await test_session.scalar(
        select(Anime).filter(
            Anime.slug == "fullmetal-alchemist-brotherhood-fc524a"
        )
    )

    anime.native_scored_by = 12
    anime.native_score = 8.5
    await test_session.commit()

    await update_scores()

    await test_session.refresh(anime)

    assert anime.native_scored_by == 0
    assert anime.native_score == 0
