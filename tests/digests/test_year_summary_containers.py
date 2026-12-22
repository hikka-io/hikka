from app.sync.digests.year_summary import generate_year_summary
from app.sync.digests.year_summary import digest_year_summary
from client_requests import request_comments_latest
from client_requests import request_comments_thread
from client_requests import request_digest_privacy
from client_requests import request_comments_write
from client_requests import request_comments_list
from client_requests import request_comments_user
from app.sync.feed import generate_feed_session
from client_requests.feed import request_feed
from client_requests import request_profile
from client_requests import request_digest
from sqlalchemy import select, delete
from datetime import datetime
from fastapi import status
from app import constants
import helpers

from app.models import (
    CommentContainer,
    WatchHistory,
    Comment,
    Digest,
    Anime,
)


async def fetch_containers(test_session):
    result = await test_session.scalars(
        select(CommentContainer).order_by(CommentContainer.name.asc())
    )

    return result.all()


async def test_year_summary_containers(
    client,
    aggregator_anime,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    user = create_test_user
    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))

    def reader_history():
        return helpers.history_entry(
            WatchHistory,
            user,
            anime,
            datetime(2026, 1, 2, 12),
            after={"status": "watching", "episodes": 1},
        )

    test_session.add(reader_history())
    await test_session.commit()

    # Every night keeps the same container
    await generate_year_summary(test_session, 2026)
    await generate_year_summary(test_session, 2026)

    # Only readers get container
    containers = await fetch_containers(test_session)
    assert len(containers) == 1

    container = containers[0]
    assert container.container_type == constants.CONTAINER_YEAR_SUMMARY
    assert container.title == "Підсумки 2026 року / testuser"
    assert container.name == "year-summary-2026"
    assert container.data == {"username": "testuser", "year": 2026}
    assert container.user_id == user.id

    await request_comments_write(
        client, get_dummy_token, "container", container.slug, "Nice year"
    )

    expected = {
        "container_type": constants.CONTAINER_YEAR_SUMMARY,
        "slug": container.slug,
        "comments_count": 1,
    }

    response = await request_digest(
        client, user.username, "year-summary-2026", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["container"] == expected

    # Removed preview leaves container and its comments
    await test_session.execute(delete(WatchHistory))
    await test_session.commit()
    await generate_year_summary(test_session, 2026)

    assert await test_session.scalar(select(Digest.id)) is None
    assert len(await fetch_containers(test_session)) == 1

    # User who comes back gets them again
    test_session.add(reader_history())
    await test_session.commit()
    await generate_year_summary(test_session, 2026)

    response = await request_digest(
        client, user.username, "year-summary-2026", get_test_token
    )

    assert response.json()["container"] == expected

    # Each year has its own container
    history = reader_history()
    history.created = datetime(2027, 1, 2, 12)
    test_session.add(history)
    await test_session.commit()
    await generate_year_summary(test_session, 2027)

    containers = await fetch_containers(test_session)
    assert [entry.name for entry in containers] == [
        "year-summary-2026",
        "year-summary-2027",
    ]


async def test_digest_without_container(
    client, create_test_user, get_test_token, test_session
):
    now = datetime(2026, 1, 1)

    test_session.add(
        Digest(
            user_id=create_test_user.id,
            name="year-summary-2025",
            created=now,
            updated=now,
            data={},
        )
    )

    # Container of another year doesn't count
    test_session.add(helpers.year_summary_container(create_test_user))
    await test_session.commit()

    response = await request_digest(
        client, create_test_user.username, "year-summary-2025", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["container"] is None


async def test_container_title_after_rename(
    client,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    monkeypatch,
    test_session,
):
    container = helpers.year_summary_container(create_test_user)
    other_container = helpers.year_summary_container(create_dummy_user)

    test_session.add_all(
        [
            helpers.year_summary_digest(create_test_user),
            helpers.year_summary_digest(create_dummy_user),
            other_container,
            container,
        ]
    )

    await test_session.commit()

    for entry in [container, other_container]:
        await request_comments_write(
            client, get_dummy_token, "container", entry.slug, "Nice year"
        )

    comments = (await test_session.scalars(select(Comment))).all()
    updated = {comment.id: comment.updated for comment in comments}
    other_updated = other_container.updated

    # Summaries are long frozen in July
    monkeypatch.setattr(
        "app.sync.digests.year_summary.digest.utcnow",
        lambda: datetime(2027, 7, 1),
    )

    create_test_user.username = "renamed"
    test_session.add(create_test_user)
    await test_session.commit()

    await digest_year_summary()

    await test_session.refresh(container)
    assert container.title == "Підсумки 2026 року / renamed"
    assert container.data == {"username": "renamed", "year": 2026}

    # Summary of user who kept username is left alone
    await test_session.refresh(other_container)
    assert other_container.title == "Підсумки 2026 року / dummy"
    assert other_container.updated == other_updated

    response = await request_comments_latest(client)
    previews = {
        entry["preview"]["slug"]: entry["preview"] for entry in response.json()
    }

    assert previews == {
        container.slug: {
            "container_data": {"username": "renamed", "year": 2026},
            "container_type": constants.CONTAINER_YEAR_SUMMARY,
            "title": "Підсумки 2026 року / renamed",
            "slug": container.slug,
            "image": None,
        },
        other_container.slug: {
            "container_data": {"username": "dummy", "year": 2026},
            "container_type": constants.CONTAINER_YEAR_SUMMARY,
            "title": "Підсумки 2026 року / dummy",
            "slug": other_container.slug,
            "image": None,
        },
    }

    # Comments themselves don't count as edited
    for comment in comments:
        await test_session.refresh(comment)
        assert comment.updated == updated[comment.id]


async def test_container_comments_private_digest(
    client,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    container = helpers.year_summary_container(create_test_user)
    other_container = helpers.year_summary_container(create_dummy_user)

    test_session.add_all(
        [
            helpers.year_summary_digest(create_test_user),
            helpers.year_summary_digest(create_dummy_user),
            other_container,
            container,
        ]
    )

    await test_session.commit()

    async def write_comment(slug):
        response = await request_comments_write(
            client, get_dummy_token, "container", slug, "Nice year"
        )

        assert response.status_code == status.HTTP_200_OK
        return response.json()["reference"]

    async def feed_references():
        response = await request_feed(client)
        return {entry["reference"] for entry in response.json()}

    async def user_references():
        response = await request_comments_user(client, "dummy")
        return {entry["reference"] for entry in response.json()["list"]}

    first = await write_comment(container.slug)
    other = await write_comment(other_container.slug)

    await generate_feed_session(test_session)
    assert await feed_references() == {first, other}

    # Comments leave feed right away, summaries of others aren't affected
    await request_digest_privacy(
        client, "year-summary-2026", True, get_test_token
    )

    assert await feed_references() == {other}
    assert await user_references() == {other}

    # New comments on private summary don't get there either
    second = await write_comment(container.slug)
    await generate_feed_session(test_session)

    assert await feed_references() == {other}
    assert await user_references() == {other}

    # Page itself still has all of them
    response = await request_comments_list(client, "container", container.slug)
    references = {entry["reference"] for entry in response.json()["list"]}
    assert references == {first, second}

    response = await request_comments_thread(client, first, get_dummy_token)
    assert response.status_code == status.HTTP_200_OK

    await request_digest_privacy(
        client, "year-summary-2026", False, get_test_token
    )

    await generate_feed_session(test_session)
    assert await feed_references() == {first, second, other}
    assert await user_references() == {first, second, other}


async def test_container_comments_deleted_digest(
    client,
    aggregator_anime,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))

    def reader_history(user):
        return helpers.history_entry(
            WatchHistory,
            user,
            anime,
            datetime(2026, 1, 2, 12),
            after={"status": "watching", "episodes": 1},
        )

    container = helpers.year_summary_container(create_test_user)
    other_container = helpers.year_summary_container(create_dummy_user)

    test_session.add_all(
        [
            helpers.year_summary_digest(create_test_user),
            helpers.year_summary_digest(create_dummy_user),
            reader_history(create_test_user),
            reader_history(create_dummy_user),
            other_container,
            container,
        ]
    )

    await test_session.commit()

    async def write_comment(slug):
        response = await request_comments_write(
            client, get_dummy_token, "container", slug, "Nice year"
        )

        assert response.status_code == status.HTTP_200_OK
        return response.json()["reference"]

    async def feed_references():
        await generate_feed_session(test_session)
        response = await request_feed(client)
        return {entry["reference"] for entry in response.json()}

    async def fetch_flags(username):
        response = await request_profile(client, username)
        return response.json()["flags"]

    create_dummy_user.flags = ["year-summary-2026"]
    create_test_user.flags = ["year-summary-2026", "year-summary-2027"]
    test_session.add_all([create_dummy_user, create_test_user])
    await test_session.commit()

    first = await write_comment(container.slug)
    other = await write_comment(other_container.slug)

    # Comments of public summaries survive nightly run
    await generate_year_summary(test_session, 2026)
    assert await feed_references() == {first, other}

    await test_session.execute(
        delete(WatchHistory).filter(WatchHistory.user == create_test_user)
    )

    await test_session.commit()
    await generate_year_summary(test_session, 2026)
    assert await feed_references() == {other}

    # Flag goes away together with summary
    assert await fetch_flags("testuser") == ["year-summary-2027"]
    assert await fetch_flags("dummy") == ["year-summary-2026"]

    # New comments don't get to feed while there is no summary
    second = await write_comment(container.slug)
    assert await feed_references() == {other}

    # Summary comes back private
    test_session.add(reader_history(create_test_user))
    await test_session.commit()
    await generate_year_summary(test_session, 2026)
    assert await feed_references() == {other}
    assert await fetch_flags("testuser") == ["year-summary-2027"]

    # Page itself still has all of them
    response = await request_comments_list(client, "container", container.slug)
    references = {entry["reference"] for entry in response.json()["list"]}
    assert references == {first, second}

    await request_digest_privacy(
        client, "year-summary-2026", False, get_test_token
    )

    assert await feed_references() == {first, second, other}
