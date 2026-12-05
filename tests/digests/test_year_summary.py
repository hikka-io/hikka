from app.sync.digests.year_summary import generate_year_summary
from app.models import Anime, Comment, WatchHistory
from client_requests import request_comments_write
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from datetime import datetime, timedelta
from sqlalchemy import select
from app.utils import utcnow
from fastapi import status
from uuid import uuid4
import helpers


async def test_year_summary(
    client,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    # Month needs more completions than its display limit of 20
    for index in range(21 - len(anime_list)):
        args = helpers.model_to_dict(anime_list[0])
        args["content_id"] = f"year-summary-{index}"
        args["slug"] = f"year-summary-{index}"
        args["id"] = uuid4()

        anime_list.append(Anime(**args))
        test_session.add(anime_list[-1])

    # Last title completed in March scores highest
    for index, anime in enumerate(anime_list):
        created = datetime(year, 3, 10, 12) + timedelta(minutes=index)

        test_session.add(
            WatchHistory(
                user_id=create_test_user.id,
                target_id=anime.id,
                created=created,
                updated=created,
                used_logs=[],
                data={
                    "new_watch": True,
                    "before": {},
                    "after": {
                        "score": 10 if index == 20 else 5,
                        "status": "completed",
                        "episodes": 1,
                    },
                },
            )
        )

    await test_session.commit()

    for text in ["First comment", "Second comment"]:
        response = await request_comments_write(
            client, get_test_token, "anime", anime_list[0].slug, text
        )

        assert response.status_code == status.HTTP_200_OK

    comment = await test_session.scalar(
        select(Comment).filter(Comment.text == "Second comment")
    )

    comment.deleted = True
    await test_session.commit()

    await generate_year_summary(test_session, year)

    response = await request_digest(
        client,
        create_test_user.username,
        f"year-summary-{year}",
        get_test_token,
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]

    # Every completion is counted while only 20 are shown
    assert data["completed_count"]["anime"]["march"] == 21
    assert len(data["completed"]["anime"]["march"]) == 20

    # Title completed past display limit still reaches top
    assert data["top"]["anime"][0]["slug"] == anime_list[20].slug
    assert data["top"]["anime"][0]["score"] == 10

    # Deleted comment isn't counted
    assert data["comments_count"] == 1
