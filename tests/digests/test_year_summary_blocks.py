from app.models import Anime, Manga, Novel, Genre, Person, Company
from app.models.association import genres_anime_association_table
from app.sync.digests.year_summary import generate_year_summary
from app.models import WatchHistory, CompanyAnime, Franchise
from app.models import MangaRead, AuthorRole, MangaAuthor
from app.models.user.history import ReadMangaHistory
from app.sync.digests.utils import DateTimeEncoder
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from sqlalchemy import insert, select
from datetime import datetime, date
from app.utils import utcnow
from fastapi import status
from uuid import uuid4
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


async def test_year_summary_activity_and_highlights(
    client,
    aggregator_anime,
    aggregator_manga,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    manga_list = list(
        await test_session.scalars(select(Manga).order_by(Manga.slug.asc()))
    )

    for anime in anime_list:
        anime.duration = 24
        anime.native_scored_by = 0

    # Second perfect score is further above community
    anime_list[0].score = 9
    anime_list[1].score = 6

    anime_list[1].ost = [
        {
            "index": 1,
            "title": "Ending",
            "author": "Ending author",
            "spotify": "https://open.spotify.com/track/ending",
            "ost_type": "ending",
        },
        {
            "index": 1,
            "title": "Opening",
            "author": "Opening author",
            "spotify": None,
            "ost_type": "opening",
        },
        {
            "index": 2,
            "title": "Linked opening",
            "author": "Linked author",
            "spotify": "https://open.spotify.com/track/opening",
            "ost_type": "opening",
        },
    ]

    test_session.add_all(
        [
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[0],
                datetime(year, 3, 1, 12),
                after={"status": "completed", "score": 10, "episodes": 12},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[1],
                datetime(year, 3, 2, 12),
                after={"status": "completed", "score": 10, "episodes": 1},
            ),
            helpers.history_entry(
                ReadMangaHistory,
                user,
                manga_list[0],
                datetime(year, 3, 5, 12),
                after={"status": "completed", "score": 8, "chapters": 10},
            ),
            # Rewatch starts over from first episode
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[2],
                datetime(year, 6, 10, 12),
                before={"status": "completed", "episodes": 5, "rewatches": 0},
                after={"status": "watching", "episodes": 2, "rewatches": 1},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[2],
                datetime(year, 6, 11, 12),
                before={"episodes": 2},
                after={"episodes": 30},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[3],
                datetime(year, 12, 1, 12),
                after={"status": "completed", "score": 5, "episodes": 1},
            ),
            helpers.watch(user, anime_list[0], "completed", 10),
            helpers.watch(user, anime_list[1], "completed", 10),
            helpers.watch(user, anime_list[2], "watching"),
            helpers.watch(user, anime_list[3], "completed", 5),
            helpers.watch(user, anime_list[4], "planned"),
            helpers.read(MangaRead, user, manga_list[0], "completed", 8),
            helpers.read(MangaRead, user, manga_list[1], "planned"),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)

    activity = data["activity"]
    year_start = date(year, 1, 1)
    march_start = (date(year, 3, 1) - year_start).days

    assert len(activity["days"]) == (date(year + 1, 1, 1) - year_start).days
    assert activity["days"][march_start : march_start + 5] == [1, 1, 0, 0, 1]
    assert activity["active_days"] == 6

    # Short streak is kept, earliest one wins between equal runs
    assert activity["streak"] == {
        "start": encoded(date(year, 3, 1)),
        "end": encoded(date(year, 3, 2)),
        "length": 2,
    }

    assert data["binges"] == []

    notes = activity["notes"]
    assert (notes["first"]["title"]["slug"], notes["first"]["score"]) == (
        anime_list[0].slug,
        10,
    )
    assert (notes["last"]["title"]["slug"], notes["last"]["score"]) == (
        anime_list[3].slug,
        5,
    )
    assert notes["first_reading"]["title"]["slug"] == manga_list[0].slug

    title_of_year = data["title_of_year"]
    assert title_of_year["title"]["slug"] == anime_list[1].slug
    assert title_of_year["score"] == 10
    assert title_of_year["community"] == 6
    assert title_of_year["tens"] == 2

    # Top breaks ties between equal scores like title of year
    assert [entry["slug"] for entry in data["top"]["anime"]] == [
        anime_list[1].slug,
        anime_list[0].slug,
    ]

    # Opening with Spotify link goes before earlier one without it
    assert title_of_year["opening"] == {
        "title": "Linked opening",
        "author": "Linked author",
        "spotify": "https://open.spotify.com/track/opening",
    }

    most_watched = data["most_watched"]
    assert most_watched["title"]["slug"] == anime_list[2].slug
    assert most_watched["minutes"] == 30 * 24
    assert (most_watched["episodes_from"], most_watched["episodes_to"]) == (
        1,
        30,
    )
    assert most_watched["status"] == "watching"

    assert data["planned"] == {"anime": 1, "manga": 1}
    assert data["user"] == {"since": encoded(user.created)}


async def test_year_summary_reading_and_taste(
    client,
    aggregator_anime,
    aggregator_manga,
    aggregator_genres,
    aggregator_people,
    aggregator_companies,
    aggregator_manga_roles,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    manga_list = list(
        await test_session.scalars(select(Manga).order_by(Manga.slug.asc()))
    )

    genres = list(
        await test_session.scalars(
            select(Genre).order_by(Genre.slug.asc()).limit(3)
        )
    )

    people = list(
        await test_session.scalars(
            select(Person).order_by(Person.slug.asc()).limit(2)
        )
    )

    companies = list(
        await test_session.scalars(
            select(Company).order_by(Company.slug.asc()).limit(2)
        )
    )

    roles = {
        role.slug: role
        for role in await test_session.scalars(select(AuthorRole))
    }

    franchise = Franchise(content_id=str(uuid4()), updated=utcnow())
    test_session.add(franchise)
    await test_session.flush()

    anime_list[0].franchise_id = franchise.id
    manga_list[0].franchise_id = franchise.id

    anime_list[0].source = "4_koma_manga"
    anime_list[0].year = 2015
    anime_list[1].source = "game"
    anime_list[1].year = 2020

    # Genre of planned title stays out of taste
    await test_session.execute(
        insert(genres_anime_association_table).values(
            [
                {"anime_id": anime_list[0].id, "genre_id": genres[0].id},
                {"anime_id": anime_list[0].id, "genre_id": genres[1].id},
                {"anime_id": anime_list[2].id, "genre_id": genres[2].id},
            ]
        )
    )

    test_session.add_all(
        [
            CompanyAnime(
                type="studio",
                company_id=companies[0].id,
                anime_id=anime_list[0].id,
            ),
            CompanyAnime(
                type="studio",
                company_id=companies[0].id,
                anime_id=anime_list[1].id,
            ),
            CompanyAnime(
                type="producer",
                company_id=companies[1].id,
                anime_id=anime_list[0].id,
            ),
            # Equal chapters go to author of both story and art
            MangaAuthor(
                person_id=people[0].id,
                manga_id=manga_list[0].id,
                roles=[roles["story"]],
            ),
            MangaAuthor(
                person_id=people[1].id,
                manga_id=manga_list[0].id,
                roles=[roles["art"], roles["story"]],
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[0],
                datetime(year, 3, 1, 12),
                after={"status": "completed", "score": 9, "episodes": 1},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[1],
                datetime(year, 3, 2, 12),
                after={"status": "completed", "score": 7, "episodes": 1},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[2],
                datetime(year, 3, 3, 12),
                after={"status": "planned"},
            ),
            helpers.history_entry(
                ReadMangaHistory,
                user,
                manga_list[0],
                datetime(year, 4, 1, 12),
                after={"status": "reading", "chapters": 30},
            ),
            helpers.history_entry(
                ReadMangaHistory,
                user,
                manga_list[1],
                datetime(year, 4, 2, 12),
                after={"status": "completed", "score": 9, "chapters": 10},
            ),
            helpers.watch(user, anime_list[0], "completed", 9),
            helpers.watch(user, anime_list[1], "completed", 7),
            helpers.watch(user, anime_list[2], "planned"),
            helpers.read(MangaRead, user, manga_list[0], "reading"),
            helpers.read(MangaRead, user, manga_list[1], "completed", 9),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)

    reading = data["reading"]
    assert reading["count"] == {"manga": 2}

    assert [
        (
            entry["title"]["slug"],
            entry["chapters"],
            entry["score"],
            entry["status"],
            entry["has_anime"],
        )
        for entry in reading["titles"]
    ] == [
        (manga_list[0].slug, 30, 0, "reading", True),
        (manga_list[1].slug, 10, 9, "completed", False),
    ]

    assert reading["author"]["person"]["slug"] == people[1].slug
    assert reading["author"]["roles"] == ["story", "art"]
    assert reading["author"]["chapters"] == 30
    assert reading["author"]["title"]["slug"] == manga_list[0].slug

    assert [
        (
            entry["anime"]["slug"],
            entry["source"]["slug"],
            entry["anime_score"],
            entry["source_score"],
            entry["source_chapters"],
            entry["anime_at"],
            entry["source_at"],
        )
        for entry in reading["crossovers"]
    ] == [
        (
            anime_list[0].slug,
            manga_list[0].slug,
            9,
            0,
            30,
            encoded(datetime(year, 3, 1, 12)),
            encoded(datetime(year, 4, 1, 12)),
        )
    ]

    taste = data["taste"]

    # Share is taken of all titles completed in year
    assert [
        (genre["slug"], genre["count"], genre["share"])
        for genre in taste["genres"]
    ] == [
        (genres[0].slug, 1, 0.333),
        (genres[1].slug, 1, 0.333),
    ]

    assert taste["sources"] == {"manga": 1, "other": 1}
    assert taste["years"] == [2015, 2020]

    oldest = min(anime_list[:2], key=lambda anime: anime.year)
    assert (taste["oldest"]["slug"], taste["oldest"]["year"]) == (
        oldest.slug,
        2015,
    )
    assert taste["studios"] == [
        {"slug": companies[0].slug, "name": companies[0].name, "count": 2}
    ]


async def test_year_summary_franchises(
    monkeypatch,
    client,
    aggregator_anime,
    aggregator_manga,
    aggregator_novel,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    manga = await test_session.scalar(select(Manga).order_by(Manga.slug.asc()))
    novel = await test_session.scalar(select(Novel).order_by(Novel.slug.asc()))

    franchise = Franchise(content_id=str(uuid4()), updated=utcnow())
    small_franchise = Franchise(content_id=str(uuid4()), updated=utcnow())
    test_session.add_all([franchise, small_franchise])
    await test_session.flush()

    for anime in anime_list:
        anime.duration = 24

    # Release year sets order, special is never a part
    # Unreleased part stays only when user has completed it
    for content, release_year, release_status, media_type in [
        (manga, 2008, "finished", None),
        (novel, 2009, "finished", None),
        (anime_list[0], 2010, "finished", "tv"),
        (anime_list[1], 2011, "finished", "special"),
        (anime_list[2], 2012, "finished", "movie"),
        (anime_list[3], 2013, "finished", "ova"),
        (anime_list[5], 2014, "announced", "tv"),
        (anime_list[6], None, "finished", "tv"),
        (anime_list[7], None, "finished", "tv"),
    ]:
        content.franchise_id = franchise.id
        content.year = release_year
        content.status = release_status
        content.start_date = None

        if media_type:
            content.media_type = media_type

    anime_list[4].franchise_id = small_franchise.id
    anime_list[4].media_type = "tv"

    test_session.add_all(
        [
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[2],
                datetime(year, 3, 1, 12),
                after={"status": "completed", "score": 9, "episodes": 1},
            ),
            helpers.history_entry(
                WatchHistory,
                user,
                anime_list[4],
                datetime(year, 3, 2, 12),
                after={"status": "completed", "episodes": 10},
            ),
            helpers.watch(user, anime_list[0], "completed", 8),
            helpers.watch(user, anime_list[2], "completed", 9),
            helpers.watch(user, anime_list[3], "planned"),
            helpers.watch(user, anime_list[4], "completed"),
            helpers.watch(user, anime_list[6], "planned"),
            helpers.watch(user, anime_list[7], "completed"),
        ]
    )

    await test_session.commit()

    monkeypatch.setattr(
        "app.sync.digests.year_summary.constants.FRANCHISE_PARTS_LIMIT", 5
    )

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)

    franchises = data["taste"]["franchises"]

    # Franchise with title completed earlier isn't new
    assert (franchises["total"], franchises["new"]) == (2, 1)

    # Named after earliest TV anime rather than earliest part
    assert franchises["largest"]["name"]["slug"] == anime_list[0].slug
    assert franchises["largest"]["done"] == 3
    assert franchises["largest"]["parts"] == 6

    # Equal parts completed in year, more time goes first
    assert [row["name"]["slug"] for row in franchises["list"]] == [
        anime_list[4].slug,
        anime_list[0].slug,
    ]

    row = franchises["list"][1]
    assert (row["done"], row["total"]) == (3, 6)

    # Parts from list stay when row is cut, rest fill in release order
    assert [
        (
            part["title"]["slug"],
            part["state"],
            part["score"],
            part["status"],
        )
        for part in row["parts"]
    ] == [
        (manga.slug, "o", None, None),
        (anime_list[0].slug, "e", 8, None),
        (anime_list[2].slug, "n", 9, None),
        (anime_list[3].slug, "h", 0, "planned"),
        (anime_list[7].slug, "e", 0, None),
    ]


async def test_year_summary_franchise_names(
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

    franchises = [
        Franchise(content_id=str(uuid4()), updated=utcnow()) for _ in range(3)
    ]

    test_session.add_all(franchises)
    await test_session.flush()

    # First part of every franchise isn't in list
    for index, (franchise, release_year, media_type) in enumerate(
        [
            (franchises[0], 2001, "tv"),
            (franchises[0], 2002, "movie"),
            (franchises[0], 2003, "tv"),
            (franchises[1], 2001, "tv"),
            (franchises[1], 2002, "movie"),
            (franchises[2], 2001, "tv"),
            (franchises[2], 2002, "special"),
        ]
    ):
        anime = anime_list[index]
        anime.franchise_id = franchise.id
        anime.media_type = media_type
        anime.year = release_year
        anime.status = "finished"
        anime.start_date = None

    for index in [1, 2, 4, 6]:
        test_session.add_all(
            [
                helpers.history_entry(
                    WatchHistory,
                    user,
                    anime_list[index],
                    datetime(year, 3, 1 + index, 12),
                    after={"status": "completed", "episodes": 1},
                ),
                helpers.watch(user, anime_list[index], "completed"),
            ]
        )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    data_franchises = data["taste"]["franchises"]

    # TV anime from list, then other part from list, then completed special
    assert {row["name"]["slug"] for row in data_franchises["list"]} == {
        anime_list[2].slug,
        anime_list[4].slug,
        anime_list[6].slug,
    }

    assert data_franchises["largest"]["name"]["slug"] == anime_list[2].slug
