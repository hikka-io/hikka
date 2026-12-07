from app.models import Anime, Comment, Genre, Manga, WatchHistory
from app.models.association import genres_anime_association_table
from app.sync.digests.year_summary import generate_year_summary
from app.models.user.history import ReadMangaHistory
from client_requests import request_comments_write
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from datetime import datetime, timedelta
from sqlalchemy import insert, select
from app.utils import utcnow
from fastapi import status
from uuid import uuid4
import helpers


async def test_year_summary(
    client,
    aggregator_anime,
    aggregator_genres,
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

    await test_session.flush()

    genres = list(
        await test_session.scalars(
            select(Genre).order_by(Genre.slug.asc()).limit(3)
        )
    )

    # Two genres on every title, third one only on two titles
    await test_session.execute(
        insert(genres_anime_association_table).values(
            [
                {"anime_id": anime.id, "genre_id": genre.id}
                for index, anime in enumerate(anime_list)
                for genre in (genres if index < 2 else genres[:2])
            ]
        )
    )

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

    assert data["version"] == 2

    # Every completion is counted while only 20 are shown
    assert data["completed_count"]["anime"]["march"] == 21
    assert len(data["completed"]["anime"]["march"]) == 20

    # Title completed past display limit still reaches top
    assert data["top"]["anime"][0]["slug"] == anime_list[20].slug
    assert data["top"]["anime"][0]["score"] == 10

    # Equal counts follow slug order, genre on two titles is left out
    assert [genre["slug"] for genre in data["genres"]["anime"]] == [
        genres[0].slug,
        genres[1].slug,
    ]
    assert data["genres"]["anime"][0]["count"] == 21

    # Deleted comment isn't counted
    assert data["comments_count"] == 1


async def test_year_summary_backfill(
    client,
    aggregator_anime,
    aggregator_manga,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    manga = await test_session.scalar(select(Manga).order_by(Manga.slug.asc()))

    for anime in anime_list:
        anime.duration = 24

    # Normal days around one day of filling in list by hand
    watch_updates = [
        (datetime(year, 1, 5, 12), anime_list[0], {}, {"episodes": 2}),
        (
            datetime(year, 1, 6, 12),
            anime_list[0],
            {"episodes": 2},
            {"episodes": 3},
        ),
        (
            datetime(year, 1, 7, 12),
            anime_list[0],
            {"episodes": 3},
            {"episodes": 4},
        ),
        (datetime(year, 2, 9, 12), anime_list[1], {}, {"episodes": 1}),
        (
            datetime(year, 2, 11, 12),
            anime_list[1],
            {"episodes": 1},
            {"episodes": 2},
        ),
    ]

    # Three titles of 20 episodes add up to 24 hours in one day
    for index, anime in enumerate(anime_list[2:5]):
        watch_updates.append(
            (
                datetime(year, 2, 10, 12) + timedelta(minutes=index),
                anime,
                {},
                {"episodes": 20, "status": "completed"},
            )
        )

    for created, anime, before, after in watch_updates:
        test_session.add(
            WatchHistory(
                user_id=create_test_user.id,
                target_id=anime.id,
                created=created,
                updated=created,
                used_logs=[],
                data={"before": before, "after": after},
            )
        )

    # Chapters keep counting when volume changes
    read_updates = [
        (datetime(year, 1, 6, 13), {}, {"chapters": 10, "volumes": 1}),
        (
            datetime(year, 1, 7, 13),
            {"chapters": 10, "volumes": 1},
            {"chapters": 15, "volumes": 2},
        ),
        (
            datetime(year, 2, 10, 13),
            {"chapters": 15, "volumes": 2},
            {"chapters": 115, "volumes": 12},
        ),
    ]

    for created, before, after in read_updates:
        test_session.add(
            ReadMangaHistory(
                user_id=create_test_user.id,
                target_id=manga.id,
                created=created,
                updated=created,
                used_logs=[],
                data={"before": before, "after": after},
            )
        )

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

    # Time stats leave out the backfill day
    assert data["duration_total"] == 6 * 24
    assert data["duration_month"]["january"] == 4 * 24
    assert data["duration_month"]["february"] == 2 * 24
    assert data["chapters_total"] == 15
    assert data["volumes_total"] == 2

    # Backfill day doesn't join days around it into binge
    assert len(data["binges"]) == 1
    assert data["binges"][0]["count"] == 3

    # Completions on backfill day are still counted
    assert data["completed_count"]["anime"]["february"] == 3
    assert data["status"]["anime"]["completed"] == 3
