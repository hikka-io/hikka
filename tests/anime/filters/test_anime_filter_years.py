from client_requests import request_anime_search
from fastapi import status


async def test_anime_filter_years(
    client, mock_meilisearch, aggregator_anime, aggregator_anime_info
):
    # Check year range between 2010 and 2018
    response = await request_anime_search(client, {"years": [2010, 2018]})

    assert response.status_code == status.HTTP_200_OK

    min_year_anime = min(response.json()["list"], key=lambda x: x["year"])
    max_year_anime = max(response.json()["list"], key=lambda x: x["year"])

    assert min_year_anime["year"] >= 2010
    assert max_year_anime["year"] <= 2018

    # Check year range between 2020 and 2023 (just in case)
    response = await request_anime_search(client, {"years": [2020, 2023]})

    assert response.status_code == status.HTTP_200_OK

    min_year_anime = min(response.json()["list"], key=lambda x: x["year"])
    max_year_anime = max(response.json()["list"], key=lambda x: x["year"])

    assert min_year_anime["year"] >= 2020
    assert max_year_anime["year"] <= 2023

    # Check for bad year placement
    response = await request_anime_search(client, {"years": [2023, 2020]})

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    # Check for negative value
    response = await request_anime_search(client, {"years": [None, -1]})

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    # Years outside of 1900-2100 are refused before any query is built
    response = await request_anime_search(
        client, {"years": [1, 3_000_000_000], "include_multiseason": True}
    )

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    # Widest allowed range still works with multiseason titles
    response = await request_anime_search(
        client,
        {
            "years": [1900, 2100],
            "include_multiseason": True,
            "season": ["winter", "fall"],
        },
    )

    assert response.status_code == status.HTTP_200_OK

    # Text search keeps database logic: (years AND seasons) OR airing seasons
    await request_anime_search(
        client,
        {
            "query": "test",
            "years": [2010, 2011],
            "include_multiseason": True,
            "season": ["summer"],
        },
    )

    assert mock_meilisearch.calls[0]["filter"] == [
        "(year>=2010 AND year<=2011 AND season IN [summer]) "
        "OR airing_seasons IN [summer_2010, summer_2011]",
    ]
