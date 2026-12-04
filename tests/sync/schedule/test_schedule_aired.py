from app.sync.schedule import build_schedule, update_schedule_aired
from unittest.mock import patch
from sqlalchemy import select
from app.models import Anime
from app import constants
import pytest


async def test_schedule_aired_no_lock(
    test_session, aggregator_anime, aggregator_anime_info
):
    test_anime = await test_session.scalar(
        select(Anime).filter(
            Anime.slug
            == "shingeki-no-kyojin-the-final-season-kanketsu-hen-833be1"
        )
    )

    test_anime.status = constants.RELEASE_STATUS_ANNOUNCED
    test_anime.episodes_total = 12
    test_anime.episodes_released = None
    test_anime.schedule = [
        {"episode": 1, "airing_at": 1681354800},
        {"episode": 2, "airing_at": 1681959600},
    ]

    await build_schedule(test_session)
    await update_schedule_aired(test_session)

    assert test_anime.episodes_released == 2
    assert test_anime.status == constants.RELEASE_STATUS_ONGOING

    # Fields shouldn't be locked from MAL updates
    assert "episodes_released" not in test_anime.ignored_fields
    assert "status" not in test_anime.ignored_fields


async def test_schedule_aired_retry_slot(
    test_session, aggregator_anime, aggregator_anime_info
):
    slugs = [
        "shingeki-no-kyojin-the-final-season-kanketsu-hen-833be1",
        "bocchi-the-rock-9e172d",
    ]

    anime_list = (
        await test_session.scalars(select(Anime).filter(Anime.slug.in_(slugs)))
    ).all()

    # Both episodes air in the same slot
    for anime in anime_list:
        anime.status = constants.RELEASE_STATUS_ANNOUNCED
        anime.episodes_total = 12
        anime.episodes_released = None
        anime.schedule = [{"episode": 1, "airing_at": 1681354800}]

    await test_session.commit()
    await build_schedule(test_session)

    commit = test_session.commit
    commits = 0

    async def flaky_commit():
        nonlocal commits
        commits += 1

        if commits == 2:
            raise ConnectionError("Database is down")

        await commit()

    # Run fails after first episode of the slot is saved
    with patch.object(test_session, "commit", new=flaky_commit):
        with pytest.raises(ConnectionError):
            await update_schedule_aired(test_session)

    await test_session.rollback()

    # Next run retries whole slot instead of skipping rest of it
    await update_schedule_aired(test_session)

    for anime in anime_list:
        await test_session.refresh(anime)
        assert anime.episodes_released == 1
