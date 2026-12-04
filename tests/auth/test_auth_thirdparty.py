from app.models import Digest
from app.utils import utcnow
from starlette import status
from app import constants
import asyncio

from tests.client_requests import (
    request_settings_ignored_notifications,
    request_settings_customization,
    request_anime_recommendations,
    request_settings_delete_image,
    request_digest_privacy_info,
    request_auth_token_request,
    request_activation_resend,
    request_auth_token_info,
    request_digest_privacy,
    request_favourite_add,
    request_client_create,
    request_manga_search,
    request_anime_search,
    request_follow_check,
    request_watch_delete,
    request_read_delete,
    request_auth_token,
    request_watch_add,
    request_read_add,
    request_watch,
    request_read,
)


async def test_auth_thirdparty(client, test_token, aggregator_anime):
    name = "thirdparty-client"
    description = "Third-party client"
    endpoint = "hikka://auth/"

    response = await request_client_create(
        client, test_token, name, description, endpoint
    )
    assert response.status_code == status.HTTP_200_OK

    client_info = response.json()

    client_reference = client_info["reference"]
    client_secret = client_info["secret"]

    response = await request_auth_token_request(
        client,
        test_token,
        client_reference,
        [
            constants.SCOPE_READ_USER_DETAILS,
            constants.SCOPE_UPDATE_WATCHLIST,
            constants.SCOPE_READ_WATCHLIST,
        ],
    )

    assert response.status_code == status.HTTP_200_OK

    request_reference = response.json()["reference"]
    assert response.json()["redirect_url"] == (
        f"hikka://auth/?reference={request_reference}"
    )

    response = await request_auth_token(
        client, request_reference, client_secret
    )
    assert response.status_code == status.HTTP_200_OK

    thirdparty_token = response.json()["secret"]

    response = await request_auth_token_info(client, thirdparty_token)
    assert response.status_code == status.HTTP_200_OK

    token_info = response.json()

    assert token_info["client"]["reference"] == client_reference

    # Watch dependencies call auth_required without scope only to get
    # the user so they must not block token which has the route scope
    response = await request_watch_add(
        client,
        "bocchi-the-rock-9e172d",
        thirdparty_token,
        {"status": "watching"},
    )
    assert response.status_code == status.HTTP_200_OK

    response = await request_watch(
        client, "bocchi-the-rock-9e172d", thirdparty_token
    )
    assert response.status_code == status.HTTP_200_OK

    response = await request_watch_delete(
        client, "bocchi-the-rock-9e172d", thirdparty_token
    )
    assert response.status_code == status.HTTP_200_OK

    # Endpoints which need scope token doesn't have are still denied
    response = await request_favourite_add(
        client, "anime", "bocchi-the-rock-9e172d", thirdparty_token
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"


async def create_thirdparty_client(client, test_token):
    response = await request_client_create(
        client,
        test_token,
        "thirdparty-client",
        "Third-party client",
        "hikka://auth/",
    )

    assert response.status_code == status.HTTP_200_OK

    return response.json()


async def get_thirdparty_token(client, test_token, client_info, scope):
    response = await request_auth_token_request(
        client, test_token, client_info["reference"], scope
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_auth_token(
        client, response.json()["reference"], client_info["secret"]
    )

    assert response.status_code == status.HTTP_200_OK

    return response.json()["secret"]


async def test_thirdparty_follow_check(client, test_token, create_dummy_user):
    client_info = await create_thirdparty_client(client, test_token)

    # Follow status belongs to follow scopes
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_FOLLOW]
    )

    response = await request_follow_check(client, token, "dummy")
    assert response.status_code == status.HTTP_200_OK

    # Favourite scope has nothing to do with it
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_FAVOURITE]
    )

    response = await request_follow_check(client, token, "dummy")
    assert response.status_code == status.HTTP_403_FORBIDDEN


async def test_thirdparty_digest_privacy(
    client, test_user, test_token, test_session
):
    now = utcnow()

    test_session.add(
        Digest(
            user_id=test_user.id,
            data={},
            created=now,
            updated=now,
            name="test",
        )
    )

    await test_session.commit()

    client_info = await create_thirdparty_client(client, test_token)

    # Upload scope has nothing to do with digests
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_UPLOAD]
    )

    response = await request_digest_privacy_info(client, "test", token)
    assert response.status_code == status.HTTP_403_FORBIDDEN

    response = await request_digest_privacy(client, "test", True, token)
    assert response.status_code == status.HTTP_403_FORBIDDEN

    # Reading privacy is part of user details
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_USER_DETAILS]
    )

    response = await request_digest_privacy_info(client, "test", token)
    assert response.status_code == status.HTTP_200_OK

    response = await request_digest_privacy(client, "test", True, token)
    assert response.status_code == status.HTTP_403_FORBIDDEN

    # And changing it has its own scope
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_UPDATE_USER_DIGESTS]
    )

    response = await request_digest_privacy(client, "test", True, token)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["private"] is True


async def test_thirdparty_customization(client, test_token):
    client_info = await create_thirdparty_client(client, test_token)

    # Customization scope used to be rejected on token request
    token = await get_thirdparty_token(
        client,
        test_token,
        client_info,
        [constants.SCOPE_UPDATE_USER_CUSTOMIZATION],
    )

    response = await request_settings_customization(
        client,
        token,
        {
            "preferences": {
                "title_language": None,
                "name_language": None,
                "effects": None,
            },
            "styles": {
                "overrides": {"light": None, "dark": None},
                "brand": None,
                "radius": None,
            },
        },
    )

    assert response.status_code == status.HTTP_200_OK


async def test_thirdparty_ignored_notifications(client, test_token):
    client_info = await create_thirdparty_client(client, test_token)

    # Own scope is enough without the rest of user details
    token = await get_thirdparty_token(
        client,
        test_token,
        client_info,
        [constants.SCOPE_UPDATE_USER_NOTIFICATIONS],
    )

    response = await request_settings_ignored_notifications(client, token, [])
    assert response.status_code == status.HTTP_200_OK

    # Other user details scopes don't give access to it
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_UPDATE_USER_USERNAME]
    )

    response = await request_settings_ignored_notifications(client, token, [])
    assert response.status_code == status.HTTP_403_FORBIDDEN

    # Whole user details group still includes it
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_UPDATE_USER_DETAILS]
    )

    response = await request_settings_ignored_notifications(client, token, [])
    assert response.status_code == status.HTTP_200_OK


def catalog_entry(response, slug):
    return next(
        entry for entry in response.json()["list"] if entry["slug"] == slug
    )


async def test_thirdparty_catalog_list_status(
    client,
    test_token,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_manga,
    aggregator_manga_info,
):
    response = await request_watch_add(
        client, "bocchi-the-rock-9e172d", test_token, {"status": "watching"}
    )

    assert response.status_code == status.HTTP_200_OK

    # First recommendation for Shingeki no Kyojin
    response = await request_watch_add(
        client,
        "fullmetal-alchemist-brotherhood-fc524a",
        test_token,
        {"status": "planned"},
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_read_add(
        client, "manga", "berserk-fb9fbd", test_token, {"status": "reading"}
    )

    assert response.status_code == status.HTTP_200_OK

    client_info = await create_thirdparty_client(client, test_token)

    # Without list scopes catalogs treat token as anonymous
    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_USER_DETAILS]
    )

    response = await request_anime_search(client, size=100, token=token)
    assert response.status_code == status.HTTP_200_OK
    assert catalog_entry(response, "bocchi-the-rock-9e172d")["watch"] == []

    response = await request_manga_search(client, size=100, token=token)
    assert response.status_code == status.HTTP_200_OK
    assert catalog_entry(response, "berserk-fb9fbd")["read"] == []

    response = await request_anime_recommendations(
        client, "shingeki-no-kyojin-0cf69a", token
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["list"][0]["watch"] == []

    # With list scopes user's own statuses are shown
    token = await get_thirdparty_token(
        client,
        test_token,
        client_info,
        [constants.SCOPE_READ_WATCHLIST, constants.SCOPE_READ_READLIST],
    )

    response = await request_anime_search(client, size=100, token=token)
    assert response.status_code == status.HTTP_200_OK

    watch = catalog_entry(response, "bocchi-the-rock-9e172d")["watch"]
    assert watch[0]["status"] == "watching"

    response = await request_manga_search(client, size=100, token=token)
    assert response.status_code == status.HTTP_200_OK

    read = catalog_entry(response, "berserk-fb9fbd")["read"]
    assert read[0]["status"] == "reading"

    response = await request_anime_recommendations(
        client, "shingeki-no-kyojin-0cf69a", token
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["list"][0]["watch"][0]["status"] == "planned"


async def test_thirdparty_scope_checks(
    client, test_token, aggregator_manga, aggregator_manga_info
):
    response = await request_read_add(
        client, "manga", "berserk-fb9fbd", test_token, {"status": "reading"}
    )

    assert response.status_code == status.HTTP_200_OK

    client_info = await create_thirdparty_client(client, test_token)

    token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_USER_DETAILS]
    )

    # Activation emails are first-party only
    response = await request_activation_resend(client, token)

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"

    # Own schedule without watch list scope is refused instead of ignored
    response = await client.post(
        "/schedule/anime", json={"only_watch": True}, headers={"Auth": token}
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["code"] == "schedule:watch_no_user"

    # Read following needs follow scope like watch following
    response = await client.get(
        "/read/manga/berserk-fb9fbd/following", headers={"Auth": token}
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN

    follow_token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_READ_FOLLOW]
    )

    response = await client.get(
        "/read/manga/berserk-fb9fbd/following", headers={"Auth": follow_token}
    )

    assert response.status_code == status.HTTP_200_OK

    # Reading entry needs read scope while deleting needs only update one
    update_token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_UPDATE_READLIST]
    )

    response = await request_read(
        client, "manga", "berserk-fb9fbd", update_token
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN

    response = await request_read_delete(
        client, "manga", "berserk-fb9fbd", update_token
    )

    assert response.status_code == status.HTTP_200_OK

    # Image delete needs only the scope of that image type
    image_token = await get_thirdparty_token(
        client, test_token, client_info, [constants.SCOPE_DELETE_USER_IMAGE]
    )

    response = await request_settings_delete_image(
        client, image_token, "avatar"
    )

    assert response.status_code == status.HTTP_200_OK

    response = await request_settings_delete_image(client, image_token, "cover")

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["code"] == "permission:denied"


async def test_thirdparty_code_redeemed_once(client, test_token):
    client_info = await create_thirdparty_client(client, test_token)

    response = await request_auth_token_request(
        client,
        test_token,
        client_info["reference"],
        [constants.SCOPE_READ_USER_DETAILS],
    )

    assert response.status_code == status.HTTP_200_OK
    request_reference = response.json()["reference"]

    # Parallel exchanges of one code give a single token
    responses = await asyncio.gather(
        *[
            request_auth_token(client, request_reference, client_info["secret"])
            for _ in range(2)
        ]
    )

    assert sorted(response.status_code for response in responses) == [
        status.HTTP_200_OK,
        status.HTTP_400_BAD_REQUEST,
    ]

    for response in responses:
        if response.status_code == status.HTTP_400_BAD_REQUEST:
            assert response.json()["code"] == "auth:token_request_expired"
