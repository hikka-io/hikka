from app.models import Notification
from app.admin import service
from sqlalchemy import select
from app import constants
import helpers


async def test_hikka_update_notification(
    test_session, create_test_user, create_dummy_user
):
    update_name = "hikka_update_1"

    # First we create system update notification
    await service.create_hikka_update_notification(
        test_session,
        update_name,
        "Update description",
        "Update title",
        "https://example.com",
    )

    # Now we check notifications for this update
    notifications_count = await service.count_hikka_update_notifications(
        test_session, update_name
    )

    # Should be 2
    assert notifications_count == 2

    # Now let's imagine we made a mistake and created it again
    await service.create_hikka_update_notification(
        test_session,
        update_name,
        "Update description",
        "Update title",
        "https://example.com",
    )

    # Now let's check notifications count again
    notifications_count = await service.count_hikka_update_notifications(
        test_session, update_name
    )

    # Still should be 2
    assert notifications_count == 2

    # Now let's imagine something horrible has happened
    # and we need to delete notification
    await service.delete_hikka_update_notification(test_session, update_name)

    # Now let's check notifications count again
    notifications_count = await service.count_hikka_update_notifications(
        test_session, update_name
    )

    # There should be no notifications
    assert notifications_count == 0


async def test_hikka_update_notification_recipients(
    test_session, create_test_user, create_dummy_user
):
    # Dummy turned system notifications off
    create_dummy_user.ignored_notifications = [
        constants.NOTIFICATION_HIKKA_UPDATE
    ]

    banned_user = await helpers.create_user(
        test_session, username="banned", email="banned@mail.com"
    )

    await helpers.create_user(
        test_session,
        username="deleted",
        email="deleted@mail.com",
        role=constants.ROLE_DELETED,
    )

    banned_user.banned = True
    await test_session.commit()

    await service.create_hikka_update_notification(
        test_session,
        "hikka_update_2",
        "Update description",
        "Update title",
        "https://example.com",
    )

    # Only user who hasn't opted out, isn't banned and isn't deleted
    result = await test_session.scalars(
        select(Notification.user_id).filter(
            Notification.data.op("->>")("update_name") == "hikka_update_2"
        )
    )

    assert result.all() == [create_test_user.id]
