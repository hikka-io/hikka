from app.sync.schedule import build_schedule
from app.utils import to_timestamp, utcnow
from datetime import timedelta
from sqlalchemy import select
from app.models import Anime
from fastapi import status
from app import constants


async def test_anime_schedule_deleted(
    client, aggregator_anime, aggregator_anime_info, test_session
):
    anime = await test_session.scalar(
        select(Anime).filter(Anime.slug == "bocchi-the-rock-9e172d")
    )

    anime.status = constants.RELEASE_STATUS_ONGOING
    anime.nsfw = False
    anime.schedule = [
        {
            "airing_at": to_timestamp(utcnow() + timedelta(days=1)),
            "episode": 1,
        }
    ]

    await test_session.commit()
    await build_schedule(test_session)

    response = await client.post("/schedule/anime", json={})

    assert response.status_code == status.HTTP_200_OK

    slugs = [entry["anime"]["slug"] for entry in response.json()["list"]]
    assert "bocchi-the-rock-9e172d" in slugs

    # Deleted anime is left out of schedule
    anime.deleted = True
    await test_session.commit()

    response = await client.post("/schedule/anime", json={})

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["pagination"]["total"] == 0
    assert response.json()["list"] == []
