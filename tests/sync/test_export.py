from client_requests import request_watch_add
from app.sync.export import rebuild_export
from app.sync.export import queue_export
from app.sync.pipeline import run_updates
from app.models import UserExport, Log
from sqlalchemy import select
from fastapi import status
from app import constants


async def test_export(
    client,
    aggregator_anime,
    aggregator_anime_info,
    create_test_user,
    get_test_token,
    test_session,
):
    response = await request_watch_add(
        client,
        "bocchi-the-rock-9e172d",
        get_test_token,
        {"status": "watching", "episodes": 3, "score": 8},
    )

    assert response.status_code == status.HTTP_200_OK

    for log in await test_session.scalars(select(Log)):
        await queue_export(test_session, log)

    await test_session.commit()

    assert (
        await run_updates(
            test_session, constants.SYNC_UPDATE_EXPORT, rebuild_export
        )
        == 1
    )

    export = await test_session.scalar(
        select(UserExport).filter(UserExport.user_id == create_test_user.id)
    )

    assert export is not None
    assert len(export.anime) == 1
    assert export.anime[0]["hikka_slug"] == "bocchi-the-rock-9e172d"
    assert export.anime[0]["score"] == 8
    assert export.manga == []
