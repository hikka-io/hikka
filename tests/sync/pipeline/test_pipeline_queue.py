from app.sync.pipeline import queue_update, run_updates
from unittest.mock import patch, AsyncMock
from app.models import SyncUpdate
from sqlalchemy import select
from app.utils import utcnow
import pytest
import uuid


async def get_updates(session, name):
    updates = await session.scalars(
        select(SyncUpdate)
        .filter(SyncUpdate.name == name)
        .order_by(SyncUpdate.key)
    )

    return updates.all()


async def test_queue_update(test_session):
    user_id = uuid.uuid4()

    await queue_update(test_session, "job", "first")
    await queue_update(test_session, "job", "first")
    await queue_update(test_session, "job", user_id)
    await queue_update(test_session, "other", "first")
    await test_session.commit()

    # Same key queued twice is one row with higher version
    assert [
        (update.key, update.version)
        for update in await get_updates(test_session, "job")
    ] == sorted([("first", 2), (str(user_id), 1)])

    rebuilt = []

    async def rebuild(session, key):
        rebuilt.append(key)

        # Key is queued again while its rebuild is running
        if rebuilt == ["first"]:
            await queue_update(session, "job", "first")

    assert await run_updates(test_session, "job", rebuild) == 2
    assert sorted(rebuilt) == sorted(["first", str(user_id)])

    # Change queued during rebuild keeps its key for next run
    assert [
        update.key for update in await get_updates(test_session, "job")
    ] == ["first"]

    assert await run_updates(test_session, "job", rebuild) == 1
    assert await get_updates(test_session, "job") == []

    # Other jobs keep their own keys
    assert len(await get_updates(test_session, "other")) == 1


async def test_queue_failure(test_session):
    for key in ["broken", "broken-too", "fine"]:
        await queue_update(test_session, "job", key)

    await test_session.commit()

    async def rebuild(session, key):
        if key.startswith("broken"):
            raise ValueError("Broken key")

    with patch(
        "app.sync.pipeline.queue.send_failure_alert", new=AsyncMock()
    ) as alert:
        assert await run_updates(test_session, "job", rebuild) == 1

    # Failed keys stay with error and wait about a minute for retry
    updates = await get_updates(test_session, "job")
    assert [update.key for update in updates] == ["broken", "broken-too"]

    for update in updates:
        assert update.attempts == 1
        assert update.error.startswith("ValueError")
        assert 50 < (update.retry_after - utcnow()).total_seconds() <= 60

    # Alert is sent once when job starts failing
    assert alert.await_count == 1

    # Keys waiting for retry are skipped
    assert await run_updates(test_session, "job", rebuild) == 0


async def test_queue_temporary_error(test_session):
    await queue_update(test_session, "job", "first")
    await test_session.commit()

    async def rebuild(session, key):
        raise OSError("Database is down")

    with pytest.raises(OSError):
        await run_updates(test_session, "job", rebuild)

    # Key is left untouched for next run
    [update] = await get_updates(test_session, "job")
    assert update.attempts == 0
    assert update.retry_after is None
