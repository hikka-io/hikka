from docs.scripts.fix_favourites_count import recalculate_favourites_count
from sqlalchemy import select, update
from app.models import Anime
from fastapi import status
from app import constants
import helpers

from client_requests import (
    request_create_collection,
    request_favourite_delete,
    request_collection_info,
    request_characters_info,
    request_favourite_add,
    request_anime_search,
    request_manga_search,
    request_novel_search,
    request_people_info,
    request_collections,
    request_anime_info,
    request_manga_info,
    request_novel_info,
)


async def test_favourite_count(
    client,
    aggregator_genres,
    aggregator_companies,
    aggregator_anime,
    aggregator_anime_info,
    aggregator_manga,
    aggregator_manga_info,
    aggregator_novel,
    aggregator_novel_info,
    aggregator_characters,
    aggregator_people,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    entries = [
        ("anime", "bocchi-the-rock-9e172d", request_anime_info),
        ("manga", "fullmetal-alchemist-7ef8d2", request_manga_info),
        (
            "novel",
            "kono-subarashii-sekai-ni-shukufuku-wo-cc5525",
            request_novel_info,
        ),
        ("character", "levi-565409", request_characters_info),
        ("person", "makoto-shinkai-943611", request_people_info),
    ]

    for content_type, slug, request_info in entries:
        response = await request_info(client, slug)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["favourites_count"] == 0

        for token in [get_test_token, get_dummy_token]:
            response = await request_favourite_add(
                client, content_type, slug, token
            )

            assert response.status_code == status.HTTP_200_OK

    # Pipeline recounts favourites from favourite logs
    await helpers.run_pipeline(test_session)

    for content_type, slug, request_info in entries:
        response = await request_info(client, slug)
        assert response.json()["favourites_count"] == 2

    for slug, request_search in [
        ("bocchi-the-rock-9e172d", request_anime_search),
        ("fullmetal-alchemist-7ef8d2", request_manga_search),
        ("kono-subarashii-sekai-ni-shukufuku-wo-cc5525", request_novel_search),
    ]:
        response = await request_search(client, {"sort": ["favourited_by:desc"]})
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["list"][0]["slug"] == slug

        response = await request_search(client, {"sort": ["favourited_by:asc"]})
        assert response.status_code == status.HTTP_200_OK
        response = await request_search(
            client,
            {"sort": ["favourited_by:asc"]},
            page=response.json()["pagination"]["pages"],
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["list"][-1]["slug"] == slug

    response = await request_favourite_delete(
        client, "anime", "bocchi-the-rock-9e172d", get_dummy_token
    )

    assert response.status_code == status.HTTP_200_OK

    await helpers.run_pipeline(test_session)

    response = await request_anime_info(client, "bocchi-the-rock-9e172d")
    assert response.json()["favourites_count"] == 1

    # Count is only part of direct info response
    response = await request_anime_search(client)

    assert response.status_code == status.HTTP_200_OK
    assert "favourites_count" not in response.json()["list"][0]

    # Fix script puts drifted counts back in line with favourites
    await test_session.execute(update(Anime).values(favourites_count=7))
    await test_session.commit()

    await recalculate_favourites_count(test_session)

    result = await test_session.scalars(
        select(Anime.slug)
        .filter(Anime.favourites_count != 0)
        .execution_options(populate_existing=True)
    )

    assert result.all() == ["bocchi-the-rock-9e172d"]

    response = await request_anime_info(client, "bocchi-the-rock-9e172d")
    assert response.json()["favourites_count"] == 1


async def test_favourite_count_collections(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    create_dummy_user,
    get_test_token,
    get_dummy_token,
    test_session,
):
    response = await request_create_collection(
        client,
        get_test_token,
        {
            "title": "Test collection",
            "tags": [],
            "content_type": "anime",
            "description": "Description",
            "labels_order": [],
            "visibility": constants.COLLECTION_PUBLIC,
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "fullmetal-alchemist-brotherhood-fc524a",
                    "comment": None,
                    "label": None,
                    "order": 1,
                }
            ],
        },
    )

    assert response.status_code == status.HTTP_200_OK
    reference = response.json()["reference"]

    response = await request_collection_info(client, reference)
    assert response.json()["favourites_count"] == 0

    for token in [get_test_token, get_dummy_token]:
        response = await request_favourite_add(
            client, "collection", reference, token
        )

        assert response.status_code == status.HTTP_200_OK

    await helpers.run_pipeline(test_session)

    response = await request_collection_info(client, reference)
    assert response.json()["favourites_count"] == 2

    # Collection lists leave the count out
    response = await request_collections(client)

    assert response.status_code == status.HTTP_200_OK
    assert "favourites_count" not in response.json()["list"][0]
