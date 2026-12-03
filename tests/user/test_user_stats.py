from app.sync.digests.user_stats import generate_user_stats
from app.sync.digests.user_stats import rebuild_user_stats
from app.sync.digests.user_stats import queue_user_stats
from client_requests import request_comments_write
from client_requests import request_comments_hide
from client_requests import request_favourite_add
from client_requests import request_user_stats
from app.models import Digest, SyncUpdate, Log
from app.sync.pipeline import run_updates
from sqlalchemy import select, delete
from fastapi import status
from app import constants


async def test_user_stats_favourites(
    client,
    create_test_user,
    aggregator_anime,
    aggregator_people,
    get_test_token,
    test_session,
):
    # Add both anime and person to favourite
    await request_favourite_add(
        client, "anime", "bocchi-the-rock-9e172d", get_test_token
    )

    await request_favourite_add(
        client, "person", "makoto-shinkai-943611", get_test_token
    )

    # Build user stats digest out of favourite logs
    await generate_user_stats(test_session)

    response = await request_user_stats(client, "testuser")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["favourites_count"]["anime"] == 1
    assert response.json()["favourites_count"]["person"] == 1
    assert response.json()["favourites_count"]["character"] == 0

    # Queued rebuild should produce the same stats
    await test_session.execute(delete(Digest))

    for log in await test_session.scalars(select(Log)):
        await queue_user_stats(test_session, log)

    await test_session.commit()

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

    for log in await test_session.scalars(select(Log)):
        await queue_user_stats(test_session, log)

    await test_session.commit()

    # Only comment author is queued and not the admin
    updates = await test_session.scalars(select(SyncUpdate))
    assert [entry.key for entry in updates] == [str(create_dummy_user.id)]

    await run_updates(
        test_session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
    )

    response = await request_user_stats(client, "dummy")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["comments_count"] == 0
