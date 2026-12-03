from app.models import SystemTimestamp, SyncFailure, Log
from app.sync.pipeline.retry import retry_failures
from unittest.mock import patch, AsyncMock
from app.sync.pipeline import process_logs
from sqlalchemy import select, func
from datetime import timedelta
from app.utils import utcnow
import pytest


async def create_failures(session, action_funcs):
    now = utcnow()

    session.add(
        SystemTimestamp(name="pipeline", timestamp=now - timedelta(hours=1))
    )

    session.add_all(
        [
            Log(
                log_type="a",
                created=now - timedelta(minutes=10 - n),
                data={"n": n},
            )
            for n in [1, 2, 3]
        ]
    )

    await session.commit()

    with patch("app.sync.pipeline.runner.send_failure_alert", new=AsyncMock()):
        await process_logs(session, {"a": action_funcs}, lag=timedelta(0))


async def get_failures(session):
    result = await session.execute(
        select(SyncFailure.action, Log.data["n"].as_integer(), SyncFailure)
        .join(Log, Log.id == SyncFailure.log_id)
        .order_by(Log.created)
    )

    return [(action, n, failure) for action, n, failure in result]


async def test_pipeline_retry(test_session):
    broken_logs = {1, 2, 3}
    seen = []

    async def broken(session, log):
        if log.data["n"] in broken_logs:
            raise ValueError("Broken log")

        seen.append(log.data["n"])

        session.add(
            SystemTimestamp(name=f"broken-{log.data['n']}", timestamp=utcnow())
        )

    async def other(session, log):
        if log.data["n"] == 1:
            raise ValueError("Other log")

    await create_failures(test_session, [broken, other])

    assert len(await get_failures(test_session)) == 4

    # Bug is fixed for first two logs only
    broken_logs = {3}

    assert await retry_failures(test_session, [broken]) == 2

    # Fixed failures run in log order and are removed
    assert seen == [1, 2]

    names = await test_session.scalars(
        select(SystemTimestamp.name)
        .filter(SystemTimestamp.name.like("broken-%"))
        .order_by(SystemTimestamp.name)
    )

    assert names.all() == ["broken-1", "broken-2"]

    # Still failing one keeps its row and actions not retried stay untouched
    failures = await get_failures(test_session)
    assert [(action, n) for action, n, _ in failures] == [
        ("other", 1),
        ("broken", 3),
    ]

    assert failures[0][2].attempts == 1
    assert failures[1][2].attempts == 2


async def test_pipeline_retry_temporary_error(test_session):
    async def flaky(session, log):
        raise ValueError("Broken log")

    await create_failures(test_session, [flaky])

    # Fixed action keeps its name but database goes down on second log
    async def flaky(session, log):
        if log.data["n"] == 2:
            raise ConnectionRefusedError("Database is down")

    with pytest.raises(ConnectionRefusedError):
        await retry_failures(test_session, [flaky])

    # Retry stops at temporary error and keeps what it fixed before it
    failures = await get_failures(test_session)
    assert [(action, n) for action, n, _ in failures] == [
        ("flaky", 2),
        ("flaky", 3),
    ]

    assert all(failure.attempts == 1 for _, _, failure in failures)

    assert await test_session.scalar(select(func.count(SyncFailure.id))) == 2
