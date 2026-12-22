from client_requests import request_comments_latest
from client_requests import request_comments_write
from client_requests import request_comments_hide
from client_requests import request_comments_list
from app.sync.feed import generate_feed_session
from client_requests.feed import request_feed
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, func
from app.utils import utcnow
from fastapi import status
from app import constants
from uuid import uuid4
import helpers
import pytest

from app.models import (
    CommentContainer,
    Notification,
    SyncFailure,
)


async def test_container_comments(
    client,
    create_dummy_user,
    create_test_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    container = helpers.year_summary_container(create_test_user)
    other_container = helpers.year_summary_container(create_dummy_user)
    test_session.add_all([container, other_container])
    await test_session.commit()

    response = await request_comments_write(
        client, get_dummy_token, "container", container.slug, "Nice year"
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["content_type"] == constants.CONTENT_CONTAINER
    assert response.json()["preview"] == {
        "container_data": {"username": "testuser", "year": 2026},
        "container_type": constants.CONTAINER_YEAR_SUMMARY,
        "title": "Підсумки 2026 року / testuser",
        "slug": container.slug,
        "image": None,
    }

    parent = response.json()["reference"]

    response = await request_comments_write(
        client, get_test_token, "container", container.slug, "Thanks", parent
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["parent"] == parent
    reply = response.json()["reference"]

    response = await request_comments_list(client, "container", container.slug)
    assert response.json()["pagination"]["total"] == 1

    await test_session.refresh(container)
    assert container.comments_count_pagination == 1
    assert container.comments_count == 2

    # Comments of one user don't show up on page of another
    response = await request_comments_list(
        client, "container", other_container.slug
    )
    assert response.json()["pagination"]["total"] == 0

    response = await request_comments_hide(client, get_test_token, reply)
    assert response.status_code == status.HTTP_200_OK

    await test_session.refresh(container)
    assert container.comments_count == 1


async def test_container_comments_bad(
    client, create_test_user, get_test_token, test_session
):
    for slug in [uuid4(), "year-summary-2026"]:
        response = await request_comments_write(
            client, get_test_token, "container", slug, "Nice year"
        )

        assert response.json()["code"] == "comment:content_not_found"
        assert response.status_code == status.HTTP_404_NOT_FOUND

    container = helpers.year_summary_container(create_test_user)
    test_session.add(container)
    await test_session.commit()

    response = await request_comments_write(
        client,
        get_test_token,
        "container",
        container.slug,
        "Nice year",
        review={"recommended": "yes"},
    )

    assert response.json()["code"] == "review:non_reviewable_content"
    assert response.status_code == status.HTTP_400_BAD_REQUEST


async def test_container_comments_feed(
    client, create_test_user, get_test_token, test_session
):
    container = helpers.year_summary_container(create_test_user)
    test_session.add(helpers.year_summary_digest(create_test_user))
    test_session.add(container)
    await test_session.commit()

    response = await request_comments_write(
        client, get_test_token, "container", container.slug, "Nice year"
    )

    reference = response.json()["reference"]

    await generate_feed_session(test_session)

    response = await request_feed(client)
    assert [entry["reference"] for entry in response.json()] == [reference]

    response = await request_feed(
        client, {"comment_content_types": ["container"]}
    )
    assert [entry["reference"] for entry in response.json()] == [reference]

    response = await request_feed(client, {"comment_content_types": ["anime"]})
    assert response.json() == []

    response = await request_comments_latest(client)
    assert [entry["reference"] for entry in response.json()] == [reference]


async def test_container_without_user(
    client, create_test_user, get_test_token, test_session
):
    def event_container():
        now = utcnow()

        return CommentContainer(
            container_type="event",
            title="Event",
            name="event",
            created=now,
            updated=now,
        )

    container = event_container()
    test_session.add(container)
    await test_session.commit()

    response = await request_comments_write(
        client, get_test_token, "container", container.slug, "Nice event"
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["preview"]["container_type"] == "event"
    assert response.json()["preview"]["container_data"] == {}

    await helpers.run_pipeline(test_session)
    assert await test_session.scalar(select(func.count(SyncFailure.id))) == 0
    assert await test_session.scalar(select(func.count(Notification.id))) == 0

    # Second container with the same name would split comments
    test_session.add(event_container())

    with pytest.raises(IntegrityError):
        await test_session.commit()

    await test_session.rollback()
