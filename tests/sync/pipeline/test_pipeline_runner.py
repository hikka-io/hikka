from sqlalchemy.exc import DBAPIError, TimeoutError as PoolTimeoutError
from app.models import SystemTimestamp, SyncFailure, Log
from app.sync.pipeline.actions import actions
from unittest.mock import patch, AsyncMock
from app.sync.pipeline import process_logs
from datetime import timedelta
from sqlalchemy import select
from app.utils import utcnow
import pytest
import uuid


async def create_logs(session):
    now = utcnow()
    base = now - timedelta(minutes=5)

    session.add(Log(log_type="a", created=base, data={"n": 0}))
    await session.commit()

    # First run starts after the latest log and handles nothing
    assert await process_logs(session, {"a": []}) == 0

    # Logs sharing time are ordered by id
    first_id, second_id = sorted([uuid.uuid4(), uuid.uuid4()])
    shared = base + timedelta(seconds=2)

    session.add_all(
        [
            Log(
                log_type="a", created=base + timedelta(seconds=1), data={"n": 1}
            ),
            Log(id=second_id, log_type="b", created=shared, data={"n": 3}),
            Log(id=first_id, log_type="a", created=shared, data={"n": 2}),
            Log(
                log_type="c", created=base + timedelta(seconds=3), data={"n": 0}
            ),
            Log(
                log_type="a", created=base + timedelta(seconds=4), data={"n": 4}
            ),
        ]
    )

    # Fresh log waits until lag passes
    session.add(
        Log(log_type="a", created=now - timedelta(seconds=2), data={"n": 5})
    )

    await session.commit()

    return base


async def get_names(session, prefix):
    names = await session.scalars(
        select(SystemTimestamp.name)
        .filter(SystemTimestamp.name.like(f"{prefix}%"))
        .order_by(SystemTimestamp.name)
    )

    return names.all()


async def get_cursor(session):
    return await session.scalar(
        select(SystemTimestamp).filter(SystemTimestamp.name == "pipeline")
    )


async def test_pipeline_order(test_session):
    base = await create_logs(test_session)

    seen = []

    async def handler(session, log):
        seen.append(log.data["n"])

    actions = {"a": [handler], "b": [handler]}

    # Small batches still go through each log once and in order
    assert await process_logs(test_session, actions, batch_size=1) == 4
    assert seen == [1, 2, 3, 4]

    cursor = await get_cursor(test_session)
    assert cursor.timestamp == base + timedelta(seconds=4)
    assert cursor.last_log_id is not None

    # Nothing new on the next run
    assert await process_logs(test_session, actions) == 0

    # Fresh log is picked up once lag allows it
    assert await process_logs(test_session, actions, lag=timedelta(0)) == 1
    assert seen == [1, 2, 3, 4, 5]


async def test_pipeline_failure(test_session):
    await create_logs(test_session)

    async def mark(session, log):
        session.add(
            SystemTimestamp(name=f"mark-{log.data['n']}", timestamp=utcnow())
        )

    async def broken(session, log):
        session.add(
            SystemTimestamp(name=f"broken-{log.data['n']}", timestamp=utcnow())
        )

        if log.data["n"] in [2, 4]:
            raise ValueError("Broken log")

    with patch(
        "app.sync.pipeline.runner.send_failure_alert", new=AsyncMock()
    ) as alert:
        processed = await process_logs(
            test_session, {"a": [mark, broken]}, lag=timedelta(0)
        )

    # Failed action is undone alone and the log still counts as handled
    assert processed == 4
    assert await get_names(test_session, "mark-") == [
        "mark-1",
        "mark-2",
        "mark-4",
        "mark-5",
    ]

    assert await get_names(test_session, "broken-") == ["broken-1", "broken-5"]

    failures = await test_session.scalars(select(SyncFailure))
    failures = failures.all()

    assert len(failures) == 2
    assert all(failure.action == "broken" for failure in failures)
    assert all(failure.attempts == 1 for failure in failures)
    assert all(failure.error.startswith("ValueError") for failure in failures)

    # Alert is sent once when action starts failing
    assert alert.await_count == 1


async def test_pipeline_temporary_error(test_session):
    base = await create_logs(test_session)

    class FakePostgresError(Exception):
        def __init__(self, sqlstate):
            self.sqlstate = sqlstate

    # Lost connection, busy pool, too many connections and server restart
    errors = [
        ConnectionRefusedError("Database is down"),
        PoolTimeoutError("Connection pool is busy"),
        DBAPIError("SELECT 1", None, FakePostgresError("53300")),
        DBAPIError("SELECT 1", None, FakePostgresError("57P03")),
    ]

    async def flaky(session, log):
        session.add(
            SystemTimestamp(name=f"flaky-{log.data['n']}", timestamp=utcnow())
        )

        if log.data["n"] == 2:
            raise error

    for error in errors:
        with pytest.raises(type(error)):
            await process_logs(test_session, {"a": [flaky]})

        # Log is rolled back and waits for next run instead of being set aside
        assert await get_names(test_session, "flaky-") == ["flaky-1"]
        assert (await test_session.scalars(select(SyncFailure))).all() == []

        cursor = await get_cursor(test_session)
        assert cursor.timestamp == base + timedelta(seconds=1)


def test_pipeline_action_names():
    # Failures and alerts are tracked by action name
    action_funcs = {func for funcs in actions.values() for func in funcs}
    names = [action_func.__name__ for action_func in action_funcs]

    assert len(names) == len(set(names))
