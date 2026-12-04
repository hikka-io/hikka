from starlette import status
from app import constants
import helpers

from tests.client_requests import (
    request_client_create,
    request_client_update,
    request_client_verify,
)


async def test_client_verify(
    client, test_session, test_token, test_user, admin_user, admin_token
):
    name = "test-client"
    description = "test client description"
    endpoint = "hikka://auth/"
    response = await request_client_create(
        client,
        test_token,
        name,
        description,
        endpoint,
    )
    assert response.status_code == status.HTTP_200_OK

    created_client = response.json()

    assert created_client["verified"] is False

    client_reference = created_client["reference"]

    # Third-party apps can't verify clients even for admins
    thirdparty_client = await helpers.create_client(
        test_session, admin_user, "test-thirdparty-client"
    )

    thirdparty_token = await helpers.create_token(
        test_session,
        admin_user.email,
        "thirdparty-admin-token",
        thirdparty_client,
        [constants.SCOPE_VERIFY_CLIENT],
    )

    response = await request_client_verify(
        client, thirdparty_token.secret, client_reference
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"

    response = await request_client_verify(
        client, admin_token, client_reference
    )
    assert response.status_code == status.HTTP_200_OK

    assert response.json()["verified"] is True

    # Badge stays while the name stays the same
    response = await request_client_update(
        client,
        test_token,
        client_reference,
        name,
        "test client description updated",
        "http://localhost/updated",
        revoke_secret=True,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["verified"] is True

    # Renaming removes the badge
    response = await request_client_update(
        client, test_token, client_reference, "test-client-renamed"
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["verified"] is False
