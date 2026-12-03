from app.sync.ranking.collections import rebuild_collection_ranking
from app.sync.ranking.collections import queue_collection_ranking
from client_requests import request_create_collection
from client_requests import request_comments_write
from app.utils import calculate_collection_ranking
from app.models import Collection, SyncUpdate, Log
from app.sync.pipeline import run_updates
from sqlalchemy import select, update
from app import constants


async def test_collection_ranking(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_dummy_user,
    create_test_user,
    get_dummy_token,
    get_test_token,
    test_session,
):
    response = await request_create_collection(
        client,
        get_dummy_token,
        {
            "title": "Test collection",
            "tags": ["romance", "comedy"],
            "content_type": "anime",
            "description": "Description",
            "labels_order": [],
            "visibility": constants.COLLECTION_PUBLIC,
            "spoiler": False,
            "nsfw": False,
            "content": [
                {
                    "slug": "bocchi-the-rock-9e172d",
                    "comment": None,
                    "label": None,
                    "order": 1,
                },
            ],
        },
    )

    reference = response.json()["reference"]

    # Comments on anime don't touch collection ranking
    await request_comments_write(
        client,
        get_test_token,
        "anime",
        "bocchi-the-rock-9e172d",
        "Nice anime",
    )

    await request_comments_write(
        client,
        get_test_token,
        "collection",
        reference,
        "Nice collection",
    )

    await test_session.execute(update(Collection).values(system_ranking=0))

    for log in await test_session.scalars(select(Log)):
        await queue_collection_ranking(test_session, log)

    await test_session.commit()

    # Comment log is queued under its collection
    updates = await test_session.scalars(select(SyncUpdate))
    assert [entry.key for entry in updates] == [reference]

    assert (
        await run_updates(
            test_session,
            constants.SYNC_UPDATE_COLLECTION_RANKING,
            rebuild_collection_ranking,
        )
        == 1
    )

    collection = await test_session.scalar(select(Collection))
    await test_session.refresh(collection)

    assert collection.system_ranking == calculate_collection_ranking(
        0, 0, 1, collection.created
    )
