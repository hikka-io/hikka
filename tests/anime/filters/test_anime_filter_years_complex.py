from client_requests import request_anime_search
from fastapi import status


async def test_anime_filter_years_complex(
    client, mock_meilisearch, aggregator_anime, aggregator_anime_info
):
    response = await request_anime_search(
        client, {"years": [["winter", 2011], ["winter", 2013]]}
    )

    assert response.status_code == status.HTTP_200_OK

    assert len(response.json()["list"]) == 1
    assert response.json()["list"][0]["slug"] == "steinsgate-f29797"

    # Text search builds the same season range filter
    await request_anime_search(
        client,
        {"query": "test", "years": [["winter", 2011], ["spring", 2011]]},
    )

    await request_anime_search(
        client,
        {
            "query": "test",
            "years": [["winter", 2011], ["spring", 2011]],
            "season": ["fall"],
        },
    )

    assert mock_meilisearch.calls[0]["filter"] == [
        "airing_seasons IN [winter_2011, spring_2011]"
    ]

    assert mock_meilisearch.calls[1]["filter"] == [
        "(season IN [fall]) OR airing_seasons IN [winter_2011, spring_2011]"
    ]

    # Reversed seasons within one year match nothing
    response = await request_anime_search(
        client, {"years": [["fall", 2011], ["winter", 2011]]}
    )

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    # Season ranges are bound by the same years limit
    response = await request_anime_search(
        client, {"years": [["winter", 1900], ["fall", 1_000_000_000_000]]}
    )

    assert response.json()["code"] == "system:validation_error"
    assert response.status_code == status.HTTP_400_BAD_REQUEST
