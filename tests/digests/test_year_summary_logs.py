from app.sync.digests.year_summary import generate_year_summary
from app.models import Anime, Manga, WatchHistory, AnimeWatch
from app.models.user.history import ReadMangaHistory
from app.sync.digests.utils import DateTimeEncoder
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from app.models import Log, MangaRead
from sqlalchemy import select
from datetime import datetime
from app.utils import utcnow
from fastapi import status
import helpers
import json


def encoded(value):
    return json.loads(json.dumps(value, cls=DateTimeEncoder))


async def year_digest(client, user, token, year):
    response = await request_digest(
        client, user.username, f"year-summary-{year}", token
    )

    assert response.status_code == status.HTTP_200_OK
    return response.json()["data"]


def log_entry(user, log_type, target, created, data=None):
    return Log(
        user_id=user.id,
        log_type=log_type,
        target_id=target.id,
        created=created,
        data=data or {},
    )


def score_log(user, target, created, old, new, content_type=None):
    data = {"before": {"score": old}, "after": {"score": new}}

    if content_type:
        data["content_type"] = content_type

    return log_entry(
        user,
        "read_update" if content_type else "watch_update",
        target,
        created,
        data,
    )


async def test_year_summary_heatmap(
    client,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))
    anime.duration = 24

    late_evening = datetime(year, 1, 5, 21, 30)
    morning = datetime(year, 1, 6, 8, 0)
    backfill_day = datetime(year, 1, 10, 12, 0)

    test_session.add_all(
        [
            helpers.history_entry(
                WatchHistory,
                user,
                anime,
                late_evening,
                after={"status": "watching", "episodes": 1},
            ),
            # Fifty episodes in one day is list filled in by hand
            helpers.history_entry(
                WatchHistory,
                user,
                anime,
                backfill_day,
                before={"episodes": 1},
                after={"episodes": 51},
            ),
            log_entry(user, "watch_create", anime, late_evening),
            log_entry(user, "watch_update", anime, morning),
            log_entry(user, "read_update", anime, morning),
            log_entry(user, "watch_update", anime, backfill_day),
            log_entry(user, "comment_write", anime, morning),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    activity = data["activity"]

    expected = [[0] * 24 for _ in range(7)]

    for created, count in [(late_evening, 1), (morning, 2)]:
        local = utc_to_kyiv(created)
        expected[local.weekday()][local.hour] += count

    assert activity["heatmap"] == expected

    # Only late evening action falls between 22:00 and 04:00 Kyiv time
    assert activity["night_share"] == 0.333


async def test_year_summary_scores(
    monkeypatch,
    client,
    aggregator_anime,
    aggregator_manga,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user
    now = utcnow()

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    manga = await test_session.scalar(select(Manga).order_by(Manga.slug.asc()))

    # User score and community score of every completed title
    titles = [
        (9, 7, 0, 0),
        (6, 5, 8.5, 60),
        (5, 0, 0, 0),
        (8, 8, 0, 0),
        (0, 7, 0, 0),
    ]

    for index, (score, mal_score, native_score, native_votes) in enumerate(
        titles
    ):
        anime = anime_list[index]
        anime.score = mal_score
        anime.native_score = native_score
        anime.native_scored_by = native_votes

        test_session.add_all(
            [
                helpers.history_entry(
                    WatchHistory,
                    user,
                    anime,
                    datetime(year, 3, 1 + index, 12),
                    after={"status": "completed", "episodes": 1},
                ),
                AnimeWatch(
                    user_id=user.id,
                    anime_id=anime.id,
                    status="completed",
                    score=score,
                    created=now,
                    updated=now,
                ),
            ]
        )

    test_session.add_all(
        [
            helpers.history_entry(
                ReadMangaHistory,
                user,
                manga,
                datetime(year, 3, 10, 12),
                after={"status": "reading", "chapters": 1},
            ),
            MangaRead(
                user_id=user.id,
                content_id=manga.id,
                status="reading",
                score=9,
                created=now,
                updated=now,
            ),
            # First old and last new score are kept
            score_log(user, anime_list[0], datetime(year, 2, 1), 7, 8),
            score_log(user, anime_list[0], datetime(year, 2, 2), 8, 9),
            score_log(user, anime_list[1], datetime(year, 2, 3), 9, 6),
            # Score changed back isn't a change
            score_log(user, anime_list[3], datetime(year, 2, 4), 8, 6),
            score_log(user, anime_list[3], datetime(year, 2, 5), 6, 8),
            # First score isn't a change
            score_log(user, anime_list[2], datetime(year, 2, 6), 0, 5),
            score_log(user, manga, datetime(year, 2, 7), 5, 9, "manga"),
            # Title without history in year is left out
            score_log(user, anime_list[5], datetime(year, 2, 8), 3, 9),
        ]
    )

    await test_session.commit()

    monkeypatch.setattr(
        "app.sync.digests.year_summary.constants.CHANGED_SCORES_LIMIT", 2
    )

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    scores = data["scores"]

    # Unscored title is left out, unknown community isn't compared
    assert scores["count"] == 4
    assert [
        (
            card["title"]["slug"],
            card["user"],
            card["community"],
            card["native"],
            card["completed_at"],
        )
        for card in scores["points"]
    ] == [
        (anime_list[0].slug, 9, 7, False, encoded(datetime(year, 3, 1, 12))),
        (anime_list[1].slug, 6, 8.5, True, encoded(datetime(year, 3, 2, 12))),
        (anime_list[2].slug, 5, None, False, encoded(datetime(year, 3, 3, 12))),
        (anime_list[3].slug, 8, 8, False, encoded(datetime(year, 3, 4, 12))),
    ]
    assert scores["compared"] == 3
    assert scores["below"] == 1
    assert scores["mean_gap"] == -0.17

    assert [
        (card["title"]["slug"], card["community"], card["native"])
        for card in scores["strictest"]
    ] == [(anime_list[1].slug, 8.5, True)]

    assert [
        (card["title"]["slug"], card["community"], card["native"])
        for card in scores["generous"]
    ] == [(anime_list[0].slug, 7, False)]

    # Biggest jumps first, count covers all changed titles
    assert [
        (entry["title"]["slug"], entry["old"], entry["new"])
        for entry in scores["changed"]
    ] == [
        (manga.slug, 5, 9),
        (anime_list[1].slug, 9, 6),
    ]

    assert scores["changed_count"] == 3
    assert (scores["changed_up"], scores["changed_down"]) == (2, 1)
