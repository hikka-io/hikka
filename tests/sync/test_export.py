from client_requests import request_watch_add
from app.sync.export import rebuild_export
from app.sync.pipeline import run_updates
from app.models import UserExport, Anime
from sqlalchemy import select, update
from fastapi import status
from app import constants
import helpers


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

    await helpers.run_pipeline(test_session)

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

    # Deleted titles are left out like in the list itself
    await test_session.execute(
        update(Anime)
        .filter(Anime.slug == "bocchi-the-rock-9e172d")
        .values(deleted=True)
    )

    await test_session.commit()

    await rebuild_export(test_session, create_test_user.id)
    await test_session.commit()

    await test_session.refresh(export)
    assert export.anime == []
