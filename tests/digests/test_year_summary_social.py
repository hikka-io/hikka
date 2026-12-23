from app.models import AnimeComment, AnimeReview, CommentVote, AnimeEdit
from app.sync.digests.year_summary import generate_year_summary
from app.models import WatchHistory, Follow, Anime, Image, Log
from app.sync.digests.utils import DateTimeEncoder
from app.comments.utils import uuid_to_path
from client_requests import request_digest
from app.common.utils import utc_to_kyiv
from sqlalchemy_utils import Ltree
from sqlalchemy import select
from datetime import datetime
from app.utils import utcnow
from fastapi import status
from app import constants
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


def preview(anime):
    return {"slug": anime.slug, "title": anime.title_ja, "image": None}


def comment(
    author,
    anime,
    created,
    parent=None,
    vote_score=0,
    total_replies=0,
    hidden=False,
):
    comment_id = uuid4()
    path = Ltree(uuid_to_path(comment_id))

    return AnimeComment(
        id=comment_id,
        author_id=author.id,
        content_id=anime.id,
        path=path if parent is None else parent.path + path,
        preview=preview(anime),
        text=f"Comment {comment_id}",
        total_replies=total_replies,
        vote_score=vote_score,
        hidden=hidden,
        private=False,
        deleted=False,
        created=created,
        updated=created,
        score=0,
    )


def comment_vote(user, target, created, score):
    return CommentVote(
        user_id=user.id,
        content_id=target.id,
        score=score,
        created=created,
        updated=created,
    )


def vote_log(user, target, created, score):
    return Log(
        user_id=user.id,
        log_type="vote_set",
        target_id=target.id,
        created=created,
        data={"content_type": "comment", "user_score": score},
    )


def follow(user, followed_user, created):
    return Follow(
        user_id=user.id,
        followed_user_id=followed_user.id,
        created=created,
    )


def edit(author, anime, created, before, after, **fields):
    return AnimeEdit(
        author_id=author.id,
        content_id=anime.id,
        content_preview={"slug": anime.slug},
        status=fields.get("edit_status", "accepted"),
        system_edit=fields.get("system_edit", False),
        before=before,
        after=after,
        created=created,
        updated=created,
    )


def watch_entry(user, anime, created):
    return helpers.history_entry(
        WatchHistory,
        user,
        anime,
        created,
        after={"status": "watching", "episodes": 1},
    )


def score_log(user, anime, created, old, new):
    return Log(
        user_id=user.id,
        log_type="watch_update",
        target_id=anime.id,
        created=created,
        data={"before": {"score": old}, "after": {"score": new}},
    )


async def test_year_summary_community(
    client,
    aggregator_anime,
    create_test_user,
    create_dummy_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user
    dummy = create_dummy_user

    other = await helpers.create_user(
        test_session, username="other", email="other@mail.com"
    )

    early = await helpers.create_user(
        test_session, username="early", email="early@mail.com"
    )

    anime_list = list(
        await test_session.scalars(select(Anime).order_by(Anime.slug.asc()))
    )

    anime = anime_list[0]
    second_anime = anime_list[1]

    best = comment(
        user, anime, datetime(year, 2, 1), vote_score=5, total_replies=2
    )

    # Equal votes go to earlier comment, hidden and old ones never count
    tied = comment(user, anime, datetime(year, 3, 1), vote_score=5)
    hidden = comment(
        user, anime, datetime(year, 3, 2), vote_score=50, hidden=True
    )
    old = comment(user, anime, datetime(year - 1, 6, 1), vote_score=100)

    dummy_comment = comment(dummy, second_anime, datetime(year, 1, 10))
    other_comment = comment(other, anime, datetime(year, 1, 11))

    test_session.add_all(
        [
            watch_entry(user, anime, datetime(year, 1, 2, 12)),
            best,
            tied,
            hidden,
            old,
            dummy_comment,
            other_comment,
        ]
    )

    await test_session.flush()

    other_reply = comment(other, anime, datetime(year, 2, 3), parent=best)

    test_session.add_all(
        [
            comment(dummy, anime, datetime(year, 2, 2), parent=best),
            other_reply,
            comment(
                user, second_anime, datetime(year, 2, 4), parent=dummy_comment
            ),
            comment(
                user, second_anime, datetime(year, 2, 5), parent=dummy_comment
            ),
            # Reply to own comment isn't conversation
            comment(user, anime, datetime(year, 2, 6), parent=best),
            comment_vote(dummy, best, datetime(year, 2, 10), 1),
            comment_vote(other, best, datetime(year, 2, 11), -1),
            comment_vote(other, tied, datetime(year, 3, 10), 1),
            comment_vote(dummy, tied, datetime(year, 4, 10), 1),
            comment_vote(user, best, datetime(year, 2, 12), 1),
            comment_vote(dummy, hidden, datetime(year, 3, 12), 1),
            comment_vote(dummy, old, datetime(year, 3, 13), 1),
            # Changed vote counts once, removed vote and own comment never
            vote_log(user, dummy_comment, datetime(year, 5, 1), 1),
            vote_log(user, dummy_comment, datetime(year, 5, 2), -1),
            vote_log(user, other_comment, datetime(year, 5, 3), 1),
            vote_log(user, other_comment, datetime(year, 5, 4), 0),
            vote_log(user, other_reply, datetime(year, 5, 5), 1),
            vote_log(user, best, datetime(year, 5, 6), 1),
            follow(dummy, user, datetime(year, 6, 1)),
            follow(user, dummy, datetime(year - 1, 6, 1)),
            follow(other, user, datetime(year, 6, 2)),
            follow(early, user, datetime(year - 1, 6, 3)),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    community = data["community"]

    assert community["comment"] == encoded(
        {
            "text": best.text,
            "content": {"content_type": "anime"} | preview(anime),
            "created": best.created,
            "votes": 5,
            "replies": 2,
        }
    )

    # Self vote and votes on hidden or old comments are left out
    assert community["votes"] == {
        "received": 2,
        "given": 2,
        "received_by_month": [0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0],
    }

    assert community["follows"] == {"new": 2, "mutual": 1}

    assert [
        (partner["username"], partner["replies"], partner["content"]["slug"])
        for partner in community["partners"]
    ] == [
        (dummy.username, 3, second_anime.slug),
        (other.username, 1, anime.slug),
    ]


async def test_year_summary_contrib(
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

    anime = anime_list[0]

    anime.image_relation = Image(
        path="test/anime.jpg", created=utcnow(), uploaded=True
    )

    rewrite = edit(
        user,
        anime,
        datetime(year, 2, 2),
        {"synopsis_ua": "Старий опис аніме"},
        {
            "synopsis_ua": "Новий і значно довший опис цього аніме "
            "про пригоди двох героїв у далекому місті"
        },
    )

    test_session.add_all(
        [
            watch_entry(user, anime, datetime(year, 1, 2, 12)),
            # Empty Ukrainian field filled in is translation
            edit(
                user,
                anime,
                datetime(year, 2, 1),
                {"title_ua": None},
                {"title_ua": "Назва"},
            ),
            rewrite,
            edit(
                user,
                anime,
                datetime(year, 2, 3),
                {"synopsis_en": "Old text"},
                {"synopsis_en": "Old text here"},
            ),
            # Denied edit counts as edit but is never featured
            edit(
                user,
                anime_list[1],
                datetime(year, 2, 4),
                {"synopsis_ua": None},
                {"synopsis_ua": "Дуже довгий опис, якого ніхто не прийняв"},
                edit_status="denied",
            ),
            edit(
                user,
                anime_list[2],
                datetime(year, 2, 5),
                {"title_ua": None},
                {"title_ua": "Системна назва"},
                system_edit=True,
            ),
            edit(
                user,
                anime_list[3],
                datetime(year - 1, 6, 1),
                {"title_ua": None},
                {"title_ua": "Торішня назва"},
            ),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    contrib = data["contrib"]

    assert contrib["edits"] == {
        "total": 4,
        "accepted": 3,
        "translations": 1,
        "pages": 2,
    }

    assert contrib["featured_edit"] == {
        "edit_id": rewrite.edit_id,
        "created": encoded(datetime(year, 2, 2)),
        "content": {
            "content_type": "anime",
            "slug": anime.slug,
            "image": constants.CDN_ENDPOINT + "test/anime.jpg",
        },
        "field": "synopsis_ua",
        "before": "Старий опис аніме",
        "after": "Новий і значно довший опис цього аніме "
        "про пригоди двох героїв у далекому місті",
        "status": "accepted",
    }


async def test_year_summary_featured_edit_minimum(
    client,
    aggregator_anime,
    create_test_user,
    get_test_token,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user

    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))

    test_session.add_all(
        [
            watch_entry(user, anime, datetime(year, 1, 2, 12)),
            # Mark added to last word is too small to show
            edit(
                user,
                anime,
                datetime(year, 2, 1),
                {"synopsis_ua": "Короткий опис аніме"},
                {"synopsis_ua": "Короткий опис аніме!\n"},
            ),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)

    assert data["contrib"]["edits"]["accepted"] == 1
    assert "featured_edit" not in data["contrib"]


async def test_year_summary_reviews(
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

    # Recommendation, comment hidden and review created in year
    reviews = [
        ("yes", False, year),
        ("yes", False, year),
        ("maybe", False, year),
        ("no", False, year),
        ("yes", True, year),
        ("yes", False, year - 1),
    ]

    review_comments = [
        comment(
            user,
            anime_list[index],
            datetime(review_year, 3, 1),
            hidden=hidden,
        )
        for index, (_, hidden, review_year) in enumerate(reviews)
    ]

    test_session.add_all(
        review_comments
        + [
            watch_entry(user, anime, datetime(year, 1, 2, 12))
            for anime in anime_list[:6]
        ]
        + [helpers.watch(user, anime, "watching") for anime in anime_list[:6]]
    )

    await test_session.flush()

    test_session.add_all(
        [
            AnimeReview(
                author_id=user.id,
                content_id=anime_list[index].id,
                comment_id=review_comments[index].id,
                recommended=recommended,
                created=datetime(review_year, 3, 1),
                updated=datetime(review_year, 3, 1),
                score=0,
            )
            for index, (recommended, _, review_year) in enumerate(reviews)
        ]
        + [
            # Biggest drop of recommended title is odd one
            score_log(user, anime_list[0], datetime(year, 4, 1), 9, 6),
            score_log(user, anime_list[1], datetime(year, 4, 2), 8, 7),
            score_log(user, anime_list[2], datetime(year, 4, 3), 9, 5),
            score_log(user, anime_list[4], datetime(year, 4, 4), 10, 2),
            score_log(user, anime_list[5], datetime(year, 4, 5), 10, 2),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    data = await year_digest(client, user, get_test_token, year)
    reviews = data["reviews"]

    assert reviews["odd"]["title"]["slug"] == anime_list[0].slug

    assert {key: value for key, value in reviews.items() if key != "odd"} == {
        "yes": 2,
        "maybe": 1,
        "no": 1,
    }

    assert (reviews["odd"]["score"], reviews["odd"]["was"]) == (6, 9)
