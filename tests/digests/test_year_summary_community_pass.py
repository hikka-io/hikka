from app.models import WatchHistory, AnimeWatch, Digest, Anime, Genre
from app.models.association import genres_anime_association_table
from app.sync.digests.year_summary import generate_year_summary
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from sqlalchemy import insert, select
from datetime import datetime
from app.utils import utcnow
from fastapi import status
import helpers

from app.sync.digests.year_summary.persona import (
    summarize_personas,
    find_traits,
)


async def year_digest(client, user, token, year):
    response = await request_digest(
        client, user.username, f"year-summary-{year}", token
    )

    assert response.status_code == status.HTTP_200_OK
    return response.json()["data"]


async def test_year_summary_gems_and_hikka(
    client,
    aggregator_anime,
    aggregator_genres,
    create_test_user,
    create_dummy_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user
    dummy = create_dummy_user
    now = utcnow()

    other = await helpers.create_user(
        test_session, username="other", email="other@mail.com"
    )

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    genre = await test_session.scalar(select(Genre).order_by(Genre.slug.asc()))

    popular, liked, rare, planned = anime_list[:4]

    popular.source = "manga"
    liked.source = "manga"
    rare.source = "original"

    await test_session.execute(
        insert(genres_anime_association_table).values(
            anime_id=popular.id, genre_id=genre.id
        )
    )

    # Users, titles they completed on separate days and scores in their lists
    completions = [
        (user, [(popular, 9), (liked, 8), (rare, 8)]),
        (dummy, [(popular, 0), (liked, 0)]),
        (other, [(popular, 0)]),
    ]

    for reader, titles in completions:
        for index, (anime, score) in enumerate(titles):
            test_session.add_all(
                [
                    helpers.history_entry(
                        WatchHistory,
                        reader,
                        anime,
                        datetime(year, 3, 1 + index, 12),
                        after={"status": "completed", "episodes": 1},
                    ),
                    AnimeWatch(
                        user_id=reader.id,
                        anime_id=anime.id,
                        status="completed",
                        score=score,
                        created=now,
                        updated=now,
                    ),
                ]
            )

    # Title nobody completed in year is left out of gem cut-off
    test_session.add(
        AnimeWatch(
            user_id=other.id,
            anime_id=planned.id,
            status="planned",
            score=0,
            created=now,
            updated=now,
        )
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)

    assert data["activity"]["notes"]["popular"]["title"]["slug"] == popular.slug
    assert data["activity"]["notes"]["popular"]["list_count"] == 3

    # Fewest listed tenth of titles completed in year, scored 8 or more
    assert data["gems"]["count"] == 1
    assert [
        (gem["title"]["slug"], gem["score"], gem["list_count"])
        for gem in data["gems"]["titles"]
    ] == [(rare.slug, 8, 1)]

    hikka = data["hikka"]

    assert hikka["users"] == 3
    assert hikka["list_users"] == 3

    # Only reader active on three days is ranked
    assert hikka["titles_median"] == 3
    assert hikka["titles_percentile"] == 0

    assert [
        (entry["title"]["slug"], entry["completions"], entry["user_completed"])
        for entry in hikka["top"]
    ] == [
        (popular.slug, 3, True),
        (liked.slug, 2, True),
        (rare.slug, 1, True),
    ]

    # Three of six completions are of title with genre
    assert hikka["genres"] == {genre.slug: 0.5}
    assert hikka["sources"] == {"manga": 0.833, "original": 0.167}

    assert [trait["key"] for trait in data["persona"]["traits"]] == [
        "gems",
        "marathon",
        "breadth",
    ]

    dummy_data = await test_session.scalar(
        select(Digest.data).filter(
            Digest.name == f"year-summary-{year}",
            Digest.user_id == dummy.id,
        )
    )

    assert "persona" not in dummy_data
    assert "titles_percentile" not in dummy_data["hikka"]
    assert dummy_data["hikka"]["titles_median"] == 3


def test_year_summary_traits():
    heatmap = [[50] + [0] * 23] + [[0] * 24 for _ in range(6)]

    stats = {
        "scores": {"compared": 10, "mean_gap": -0.71},
        "gems": {"count": 2},
        "contrib": {"edits": {"total": 1, "accepted": 1}},
        "activity": {
            "heatmap": heatmap,
            "night_share": 0.4,
            "streak": {"length": 6},
        },
        "community": {"votes": {"received": 9}},
        "taste": {"genres": [{"slug": "a"}, {"slug": "b"}, {"slug": "c"}]},
    }

    reader = {
        "types": {"anime", "manga", "novel"},
        "collections": {"public": 1, "favourites": 4},
    }

    # Public collection is enough for contribution, nine votes aren't
    assert find_traits(stats, reader) == {
        "critic": {"value": -0.71},
        "gems": {"value": 2},
        "maker": {"value": 5, "edits": 1, "favourites": 4},
        "night": {"value": 0.4},
        "marathon": {"value": 6},
        "breadth": {"value": 7},
    }

    sparse_reader = {
        "types": {"anime"},
        "collections": {"public": 0, "favourites": 0},
    }

    assert find_traits({}, sparse_reader) == {
        "marathon": {"value": 0},
        "breadth": {"value": 0},
    }


def test_year_summary_persona():
    reader_traits = {
        "sparse": {"marathon": {"value": 1}, "breadth": {"value": 0}},
        "casual": {"marathon": {"value": 2}, "breadth": {"value": 5}},
        "middle": {
            "critic": {"value": -1.5},
            "marathon": {"value": 3},
            "breadth": {"value": 10},
        },
        "steady": {
            "critic": {"value": 0.5},
            "voice": {"value": 10},
            "marathon": {"value": 4},
            "breadth": {"value": 20},
        },
        "critic": {
            "critic": {"value": 2.0},
            "night": {"value": 0.6},
            "voice": {"value": 20},
            "marathon": {"value": 5},
            "breadth": {"value": 20},
        },
    }

    personas = summarize_personas(reader_traits)

    # Strict and generous scores rank by size of gap
    assert personas["critic"] == {
        "traits": [
            {"key": "critic", "value": 2.0, "percentile": 1.0},
            {"key": "night", "value": 0.6, "percentile": 0},
            {"key": "voice", "value": 20, "percentile": 1.0},
            {"key": "marathon", "value": 5, "percentile": 1.0},
            {"key": "breadth", "value": 20, "percentile": 0.75},
        ],
        "type": "critic",
        "suffix": "voice",
        "badges": ["marathon"],
        "rarity": 0.2,
    }

    # Equal values share lowest rank
    assert (personas["steady"]["type"], personas["steady"]["suffix"]) == (
        "marathon",
        "breadth",
    )

    for user_ref in ["sparse", "casual", "middle"]:
        assert personas[user_ref]["type"] is None
        assert personas[user_ref]["suffix"] is None
        assert personas[user_ref]["rarity"] == 0.6
