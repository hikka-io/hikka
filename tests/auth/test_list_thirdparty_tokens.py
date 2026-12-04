from starlette import status
import helpers

from tests.client_requests import (
    request_list_thirdparty_tokens,
    request_auth_token_info,
)


async def test_list_no_thirdparty_tokens(client, test_token):
    response = await request_list_thirdparty_tokens(client, test_token)
    assert response.status_code == status.HTTP_200_OK

    assert response.json()["list"] == []
    assert response.json()["pagination"] == {"total": 0, "page": 1, "pages": 0}


async def test_list_thirdparty_tokens(
    client,
    test_token,
    test_thirdparty_token,
    test_thirdparty_client,
    test_session,
    test_user,
):
    response = await request_auth_token_info(client, test_thirdparty_token)
    assert response.status_code == status.HTTP_200_OK

    token_info = response.json()

    response = await request_list_thirdparty_tokens(client, test_token)
    assert response.status_code == status.HTTP_200_OK

    assert response.json()["pagination"] == {"total": 1, "page": 1, "pages": 1}

    assert response.json()["list"] == [token_info]

    # Newer token comes first and pages keep a stable order
    newer_token = await helpers.create_token(
        test_session,
        test_user.email,
        "thirdparty-token-secret-newer",
        test_thirdparty_client,
    )

    response = await request_list_thirdparty_tokens(client, test_token)
    assert response.status_code == status.HTTP_200_OK

    references = [entry["reference"] for entry in response.json()["list"]]
    assert references == [newer_token.reference, token_info["reference"]]
