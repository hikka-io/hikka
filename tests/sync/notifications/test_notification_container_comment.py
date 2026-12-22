from client_requests import request_notifications
from client_requests import request_comments_write
from app.models import Notification
from sqlalchemy import select
from app import constants
import helpers


async def fetch_notifications(test_session):
    result = await test_session.scalars(
        select(Notification).filter(
            Notification.notification_type
            == constants.NOTIFICATION_CONTAINER_COMMENT
        )
    )

    return result.all()


async def test_notification_container_comment(
    client,
    create_dummy_user,
    create_test_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    container = helpers.year_summary_container(create_dummy_user)
    test_session.add(container)
    await test_session.commit()

    response = await request_comments_write(
        client, get_test_token, "container", container.slug, "Nice year"
    )

    reference = response.json()["reference"]

    # Reply doesn't count as comment on page
    await request_comments_write(
        client, get_test_token, "container", container.slug, "Wow", reference
    )

    await helpers.run_pipeline(test_session)

    notifications = await fetch_notifications(test_session)
    assert len(notifications) == 1

    notification = notifications[0]
    assert notification.initiator_user_id == create_test_user.id
    assert notification.user_id == create_dummy_user.id
    assert notification.data == {
        "container_type": constants.CONTAINER_YEAR_SUMMARY,
        "container_title": f"Підсумки 2026 року / {create_dummy_user.username}",
        "container_data": {
            "username": create_dummy_user.username,
            "year": 2026,
        },
        "username": create_test_user.username,
        "avatar": create_test_user.avatar,
        "base_comment_reference": reference,
        "comment_reference": reference,
        "comment_text": "Nice year",
        "content_type": "container",
        "slug": container.slug,
        "comment_depth": 1,
    }

    response = await request_notifications(client, get_dummy_token)
    assert [
        entry["notification_type"] for entry in response.json()["list"]
    ] == [constants.NOTIFICATION_CONTAINER_COMMENT]


async def test_notification_container_comment_skipped(
    client,
    create_dummy_user,
    create_test_user,
    get_test_token,
    test_session,
):
    create_dummy_user.ignored_notifications = [
        constants.NOTIFICATION_CONTAINER_COMMENT
    ]

    own_container = helpers.year_summary_container(create_test_user)
    ignored_container = helpers.year_summary_container(create_dummy_user)
    test_session.add_all([own_container, ignored_container, create_dummy_user])
    await test_session.commit()

    for container in [own_container, ignored_container]:
        await request_comments_write(
            client, get_test_token, "container", container.slug, "Nice year"
        )

    await helpers.run_pipeline(test_session)

    assert await fetch_notifications(test_session) == []
