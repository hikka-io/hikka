from client_requests import request_anime_search
from fastapi import status


async def test_anime_filter_season(
    client, mock_meilisearch, aggregator_anime, aggregator_anime_info
):
    # Get anime with fall season
    response = await request_anime_search(client, {"season": ["fall"]})

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()["list"]) == 3
    assert response.json()["list"][0]["season"] == "fall"

    # Get anime with summer season
    response = await request_anime_search(client, {"season": ["summer"]})

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()["list"]) == 2
    assert response.json()["list"][0]["season"] == "summer"

    # Get anime with both summer and fall seasons
    response = await request_anime_search(
        client, {"season": ["summer", "fall"]}
    )

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()["list"]) == 5
    assert response.json()["list"][0]["season"] == "summer"
    assert response.json()["list"][1]["season"] == "fall"

    # Text search matches any of the seasons like database search does
    await request_anime_search(
        client, {"query": "test", "season": ["summer", "fall"]}
    )

    assert mock_meilisearch.calls[0]["filter"] == ["season IN [summer, fall]"]

    # Check for bad season
    response = await request_anime_search(client, {"season": ["bad"]})

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST
