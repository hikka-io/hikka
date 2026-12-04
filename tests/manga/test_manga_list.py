from client_requests import request_manga_search
from fastapi import status


async def test_manga_list(
    client,
    aggregator_manga,
    aggregator_manga_info,
):
    # Make request to manga list
    response = await request_manga_search(client)

    assert response.status_code == status.HTTP_200_OK

    # Check pagination data
    assert response.json()["pagination"]["total"] == 4
    assert response.json()["pagination"]["pages"] == 1
    assert response.json()["pagination"]["page"] == 1

    # Check first manga slug
    assert response.json()["list"][0]["slug"] == "berserk-fb9fbd"

    # Check last manga slug
    assert response.json()["list"][3]["slug"] == "the-horizon-f9ebc0"

    # Upper bound of 0 leaves only unscored titles
    response = await request_manga_search(client, {"score": [0, 0]})

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["pagination"]["total"] == 0


async def test_manga_list_extra_fields(
    client,
    aggregator_genres,
    aggregator_magazines,
    aggregator_manga,
    aggregator_manga_info,
):
    # Catalog entries should expose genres, magazines and synopsis fields
    response = await request_manga_search(client)

    assert response.status_code == status.HTTP_200_OK

    manga = response.json()["list"][0]
    assert manga["slug"] == "berserk-fb9fbd"

    genre_slugs = sorted(genre["slug"] for genre in manga["genres"])
    assert genre_slugs == [
        "action",
        "adventure",
        "award-winning",
        "drama",
        "fantasy",
        "gore",
        "horror",
        "military",
        "mythology",
        "psychological",
        "supernatural",
    ]

    assert manga["genres"][0]["name_en"] is not None

    assert [magazine["slug"] for magazine in manga["magazines"]] == [
        "young-animal-4f9e5b"
    ]
    assert manga["magazines"][0]["name_en"] == "Young Animal"

    # Both synopsis fields must be present in the catalog response
    assert "synopsis_en" in manga
    assert "synopsis_ua" in manga
    assert manga["synopsis_en"] is not None


async def test_manga_search_query_pagination(
    client, mock_meilisearch, aggregator_manga, aggregator_manga_info
):
    # Meilisearch returns second page out of 40 results
    mock_meilisearch.hits = [
        "fb9fbd44-76f6-4b22-9438-05d7e3a43c37",
        "7ef8d2cf-0565-4ddd-9498-7fae392a7421",
    ]
    mock_meilisearch.total = 40

    response = await request_manga_search(
        client, {"query": "manga"}, page=2, size=2
    )

    assert response.status_code == status.HTTP_200_OK
    assert mock_meilisearch.calls[0]["page"] == 2

    # Total comes from Meilisearch and page is not offset second time
    assert response.json()["pagination"]["total"] == 40
    assert response.json()["pagination"]["pages"] == 20
    assert response.json()["pagination"]["page"] == 2
    assert len(response.json()["list"]) == 2


async def test_manga_search_query_order(
    client, mock_meilisearch, aggregator_manga, aggregator_manga_info
):
    # Page keeps relevance order from Meilisearch instead of catalog sort
    hits = [
        "fb9fbd44-76f6-4b22-9438-05d7e3a43c37",
        "7ef8d2cf-0565-4ddd-9498-7fae392a7421",
    ]

    slugs = []

    for order in [hits, hits[::-1]]:
        mock_meilisearch.hits = order
        mock_meilisearch.total = 2

        response = await request_manga_search(client, {"query": "manga"})
        assert response.status_code == status.HTTP_200_OK

        slugs.append([entry["slug"] for entry in response.json()["list"]])

    assert len(slugs[0]) == 2
    assert slugs[1] == slugs[0][::-1]
