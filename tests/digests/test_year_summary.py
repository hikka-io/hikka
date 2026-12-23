from app.models import Anime, Comment, Genre, Manga, WatchHistory
from app.models.association import genres_anime_association_table
from app.sync.digests.year_summary import generate_year_summary
from app.models import AnimeFavourite, MangaRead, NovelRead
from app.models import WatchDeleteHistory, Digest, Novel
from app.models.user.history import ReadMangaHistory
from app.models.user.history import ReadNovelHistory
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
        score = 10 if index == 20 else 5

        test_session.add(
            helpers.watch(create_test_user, anime, "completed", score)
        )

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
                        "score": score,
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

    test_session.add_all(
        [
            helpers.watch(create_test_user, anime_list[0], "watching"),
            helpers.watch(create_test_user, anime_list[1], "watching"),
            helpers.watch(create_test_user, anime_list[2], "completed"),
            helpers.watch(create_test_user, anime_list[3], "completed"),
            helpers.watch(create_test_user, anime_list[4], "completed"),
            helpers.read(MangaRead, create_test_user, manga, "reading"),
        ]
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


async def test_year_summary_top_fallback(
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

    for anime in anime_list:
        anime.duration = 24

    # History score, list score, episodes and status of first six titles
    # List score wins over score set in history
    watch_updates = [
        (9, 7, 1, "completed"),
        (4, 4, 12, "completed"),
        (0, 0, 1, "completed"),
        (0, 0, 10, "completed"),
        (0, 0, 5, "completed"),
        (0, 0, 11, "watching"),
    ]

    for index, (score, list_score, episodes, watch_status) in enumerate(
        watch_updates
    ):
        created = datetime(year, 1, 5 + index, 12)

        test_session.add(
            helpers.watch(
                create_test_user, anime_list[index], watch_status, list_score
            )
        )

        test_session.add(
            WatchHistory(
                user_id=create_test_user.id,
                target_id=anime_list[index].id,
                created=created,
                updated=created,
                used_logs=[],
                data={
                    "before": {},
                    "after": {
                        "score": score,
                        "status": watch_status,
                        "episodes": episodes,
                    },
                },
            )
        )

    # Removed favourite doesn't count
    for index, deleted in [(2, False), (4, True)]:
        test_session.add(
            AnimeFavourite(
                user_id=create_test_user.id,
                content_id=anime_list[index].id,
                created=datetime(year, 1, 1),
                deleted=deleted,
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

    # High score first, then unscored favourite, then most watched
    # Title scored 4 stays out despite most minutes
    assert [
        (entry["slug"], entry["reason"], entry["score"], entry["minutes"])
        for entry in data["top"]["anime"]
    ] == [
        (anime_list[0].slug, "score", 7, 24),
        (anime_list[2].slug, "favourite", None, 24),
        (anime_list[3].slug, "hours", None, 240),
    ]


async def test_year_summary_list_changes(
    client,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    for anime in anime_list:
        anime.duration = 24

    deleted, unlisted, readded, corrected, scored, unknown = anime_list[:6]

    test_session.add_all(
        [
            # Deleted title leaves nothing behind
            helpers.history_entry(
                WatchHistory,
                user,
                deleted,
                datetime(year, 1, 5, 12),
                after={"status": "completed", "episodes": 3},
            ),
            helpers.history_entry(
                WatchDeleteHistory, user, deleted, datetime(year, 2, 1, 12)
            ),
            # Same for title missing from list without delete in history
            helpers.history_entry(
                WatchHistory,
                user,
                unlisted,
                datetime(year, 1, 7, 12),
                after={"status": "completed", "episodes": 4},
            ),
            # Only progress after title came back counts
            helpers.history_entry(
                WatchHistory,
                user,
                readded,
                datetime(year, 1, 6, 12),
                after={"status": "completed", "episodes": 2},
            ),
            helpers.history_entry(
                WatchDeleteHistory, user, readded, datetime(year, 2, 2, 12)
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                readded,
                datetime(year, 3, 3, 12),
                after={"status": "completed", "episodes": 2},
            ),
            # Lowered count is a correction, rewatch starts from new count
            helpers.history_entry(
                WatchHistory,
                user,
                corrected,
                datetime(year, 4, 5, 12),
                after={"status": "watching", "episodes": 12},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                corrected,
                datetime(year, 4, 6, 12),
                before={"episodes": 12},
                after={"episodes": 10},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                corrected,
                datetime(year, 4, 7, 12),
                before={"episodes": 10, "rewatches": 0},
                after={"episodes": 3, "rewatches": 1},
            ),
            # Rows without status keep the status title had
            helpers.history_entry(
                WatchHistory,
                user,
                scored,
                datetime(year, 5, 8, 12),
                after={"status": "completed", "episodes": 1},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                scored,
                datetime(year, 5, 9, 12),
                before={"score": 0},
                after={"score": 8},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                unknown,
                datetime(year, 5, 10, 12),
                before={"episodes": 1},
                after={"episodes": 2},
            ),
            helpers.watch(user, readded, "completed"),
            helpers.watch(user, corrected, "watching"),
            helpers.watch(user, scored, "completed", 8),
            helpers.watch(user, unknown, "watching"),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    response = await request_digest(
        client, user.username, f"year-summary-{year}", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]

    assert data["status"]["anime"] == {
        "completed": 2,
        "planned": 0,
        "dropped": 0,
    }

    assert data["completed_count"]["anime"]["january"] == 0
    assert data["completed_count"]["anime"]["march"] == 1
    assert data["completed"]["anime"]["march"][0]["slug"] == readded.slug

    # Re-added 2, corrected 12 + 3, scored 1, unknown 1
    assert data["time"]["episodes"] == 19
    assert data["time"]["anime_minutes"] == 19 * 24
    assert data["time"]["anime_by_month"][:5] == [0, 0, 48, 360, 48]
    assert data["duration_total"] == 19 * 24


async def test_year_summary_reading_and_batches(
    monkeypatch,
    client,
    aggregator_anime,
    aggregator_manga,
    aggregator_novel,
    create_test_user,
    create_dummy_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))
    manga = await test_session.scalar(select(Manga).order_by(Manga.slug.asc()))
    novel = await test_session.scalar(select(Novel).order_by(Novel.slug.asc()))

    anime.duration = 24

    test_session.add_all(
        [
            helpers.history_entry(
                ReadMangaHistory,
                user,
                manga,
                datetime(year, 1, 5, 12),
                after={"status": "reading", "chapters": 10},
            ),
            # Volume without chapters falls back to volume minutes
            helpers.history_entry(
                ReadNovelHistory,
                user,
                novel,
                datetime(year, 1, 6, 12),
                after={"status": "reading", "volumes": 1},
            ),
            helpers.history_entry(
                ReadNovelHistory,
                user,
                novel,
                datetime(year, 2, 7, 12),
                before={"chapters": 0},
                after={"chapters": 4},
            ),
            helpers.history_entry(
                WatchHistory,
                create_dummy_user,
                anime,
                datetime(year, 1, 8, 12),
                after={"status": "watching", "episodes": 5},
            ),
            helpers.read(MangaRead, user, manga, "reading"),
            helpers.read(NovelRead, user, novel, "reading"),
            helpers.watch(create_dummy_user, anime, "watching"),
        ]
    )

    await test_session.commit()

    # Every reader in own batch must not leak into another one
    monkeypatch.setattr("app.sync.digests.year_summary.constants.BATCH_SIZE", 1)

    await generate_year_summary(test_session, year)

    response = await request_digest(
        client, user.username, f"year-summary-{year}", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]

    assert data["time"] == {
        "reading_minutes": {"manga": 10 * 5, "novel": 240 + 4 * 10},
        "reading_by_month": {
            "manga": [50] + [0] * 11,
            "novel": [240, 40] + [0] * 10,
        },
        "chapters": {"manga": 10, "novel": 4},
        "volumes": {"manga": 0, "novel": 1},
    }

    assert data["chapters_total"] == 14
    assert data["duration_total"] == 0

    dummy_digest = await test_session.scalar(
        select(Digest).filter(
            Digest.user_id == create_dummy_user.id,
            Digest.name == f"year-summary-{year}",
        )
    )

    assert dummy_digest.data["time"] == {
        "anime_minutes": 5 * 24,
        "anime_by_month": [120] + [0] * 11,
        "episodes": 5,
    }
