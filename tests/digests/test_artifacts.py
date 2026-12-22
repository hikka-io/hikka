from client_requests import request_digest_privacy
from client_requests import request_profile
from client_requests import request_digest
from client_requests import request_me
from app.models import Digest, Log
from sqlalchemy import select
from app.utils import utcnow
from fastapi import status
from app import constants


async def test_digests(
    client,
    create_dummy_user,
    create_test_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    now = utcnow()
    digest = Digest(
        **{
            "user_id": create_test_user.id,
            "data": {"hello": "there"},
            "created": now,
            "updated": now,
            "name": "test",
        }
    )

    test_session.add(digest)
    await test_session.commit()

    response = await request_digest(
        client,
        create_test_user.username,
        "test",
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND

    response = await request_digest(
        client, create_test_user.username, "test", get_dummy_token
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND

    response = await request_digest(
        client, create_test_user.username, "test", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK

    # Setting artifat to be public
    response = await request_digest_privacy(
        client, "test", False, get_test_token
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_digest(
        client,
        create_test_user.username,
        "test",
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_digest(
        client, create_test_user.username, "test", get_dummy_token
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_digest(
        client, create_test_user.username, "test", get_test_token
    )

    assert response.status_code == status.HTTP_200_OK

    # Same value again changes nothing and writes no log
    response = await request_digest_privacy(
        client, "test", False, get_test_token
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["private"] is False

    result = await test_session.scalars(
        select(Log.data).filter(Log.log_type == constants.LOG_ARTIFACT_PRIVACY)
    )

    assert result.all() == [{"private": False}]


async def test_digest_flags(
    client,
    create_test_user,
    create_dummy_user,
    get_test_token,
    test_session,
):
    now = utcnow()

    test_session.add_all(
        [
            Digest(
                user_id=user.id,
                created=now,
                updated=now,
                name=name,
                data={},
            )
            for user in [create_test_user, create_dummy_user]
            for name in ["activity", "year-summary-2026", "year-summary-2027"]
        ]
    )

    await test_session.commit()

    async def set_privacy(name, private):
        response = await request_digest_privacy(
            client, name, private, get_test_token
        )

        assert response.status_code == status.HTTP_200_OK

    async def fetch_flags(username):
        response = await request_profile(client, username)
        assert response.status_code == status.HTTP_200_OK
        return response.json()["flags"]

    # Digests are private by default
    assert await fetch_flags("testuser") == []

    await set_privacy("year-summary-2026", False)
    await set_privacy("year-summary-2027", False)

    # Same value again doesn't duplicate flag
    await set_privacy("year-summary-2027", False)

    # Only year summaries have flags
    await set_privacy("activity", False)

    flags = ["year-summary-2026", "year-summary-2027"]
    assert await fetch_flags("testuser") == flags

    response = await request_me(client, get_test_token)
    assert response.json()["flags"] == flags

    # Digests of others don't matter
    assert await fetch_flags("dummy") == []

    await set_privacy("year-summary-2026", True)
    assert await fetch_flags("testuser") == ["year-summary-2027"]

    await set_privacy("year-summary-2027", True)
    assert await fetch_flags("testuser") == []
