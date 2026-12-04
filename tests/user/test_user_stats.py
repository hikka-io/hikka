from app.sync.digests.user_stats import rebuild_user_stats
from app.sync.digests.activity import rebuild_activity
from client_requests import request_comments_write
from client_requests import request_comments_edit
from client_requests import request_comments_hide
from client_requests import request_favourite_add
from client_requests import request_create_edit
from client_requests import request_user_stats
from app.models import SyncUpdate, Comment
from app.sync.pipeline import run_updates
from sqlalchemy import select, update
from fastapi import status
from app import constants
import helpers


async def test_user_stats_favourites(
    client,
    create_test_user,
    aggregator_anime,
    aggregator_people,
    get_test_token,
    test_session,
):
    # User without stats digest gets zero counts
    response = await request_user_stats(client, "testuser")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["favourites_count"]["anime"] == 0
    assert response.json()["comments_count"] == 0

    # Add both anime and person to favourite
    await request_favourite_add(
        client, "anime", "bocchi-the-rock-9e172d", get_test_token
    )

    await request_favourite_add(
        client, "person", "makoto-shinkai-943611", get_test_token
    )

    # Both favourite logs queue one stats rebuild for the user
    await helpers.run_pipeline(test_session)

    assert (
        await run_updates(
            test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
        )
        == 1
    )

    response = await request_user_stats(client, "testuser")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["favourites_count"]["anime"] == 1
    assert response.json()["favourites_count"]["person"] == 1
    assert response.json()["favourites_count"]["character"] == 0


async def test_user_stats_comment_hide(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_admin,
    create_dummy_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    response = await request_comments_write(
        client, get_dummy_token, "edit", "17", "Old text"
    )

    # Admin hides comment written by dummy user
    response = await request_comments_hide(
        client, get_test_token, response.json()["reference"]
    )

    assert response.status_code == status.HTTP_200_OK

    await helpers.run_pipeline(test_session)

    # Only comment author is queued and not the admin
    updates = await test_session.scalars(
        select(SyncUpdate).filter(
            SyncUpdate.name == constants.SYNC_UPDATE_USER_STATS
        )
    )

    assert [entry.key for entry in updates] == [str(create_dummy_user.id)]

    await run_updates(
        test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
    )

    response = await request_user_stats(client, "dummy")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["comments_count"] == 0


async def test_user_stats_refresh(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user_admin,
    get_test_token,
    test_session,
):
    # Auto accepted edit refreshes stats and activity
    response = await request_create_edit(
        client,
        get_test_token,
        "anime",
        "bocchi-the-rock-9e172d",
        {
            "description": "Brief description",
            "after": {"title_en": "Bocchi The Rock!"},
            "auto": True,
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == constants.EDIT_ACCEPTED

    await helpers.run_pipeline(test_session)

    assert (
        await run_updates(
            test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
        )
        == 1
    )

    assert (
        await run_updates(
            test_session, constants.SYNC_UPDATE_ACTIVITY, rebuild_activity
        )
        == 1
    )

    response = await request_user_stats(client, "testuser")
    assert response.json()["edits_count"] == 1

    response = await request_comments_write(
        client, get_test_token, "edit", "17", "Old text"
    )

    comment_reference = response.json()["reference"]

    await helpers.run_pipeline(test_session)
    await run_updates(
        test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
    )

    response = await request_user_stats(client, "testuser")
    assert response.json()["comments_count"] == 1

    # Comment edit may add or remove review and refreshes stats
    response = await request_comments_edit(
        client, get_test_token, comment_reference, "New text"
    )

    assert response.status_code == status.HTTP_200_OK

    await helpers.run_pipeline(test_session)

    assert (
        await run_updates(
            test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
        )
        == 1
    )

    # Private comments aren't counted, like in the comment list
    await test_session.execute(update(Comment).values(private=True))
    await test_session.commit()

    await rebuild_user_stats(test_session, create_test_user_admin.id)
    await test_session.commit()

    response = await request_user_stats(client, "testuser")
    assert response.json()["comments_count"] == 0
