from client_requests import request_digest_privacy
from client_requests import request_digest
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
