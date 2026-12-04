from .utils import is_temporary_error, send_failure_alert
from app.models import SystemTimestamp, SyncFailure, Log
from sqlalchemy import select, desc, exists, and_, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import timedelta
from app.utils import utcnow
from uuid import UUID


async def get_or_create_cursor(session: AsyncSession) -> SystemTimestamp:
    if cursor := await session.scalar(
        select(SystemTimestamp).filter(SystemTimestamp.name == "pipeline")
    ):
        return cursor

    # First run starts after the latest log
    latest = await session.scalar(
        select(Log).order_by(desc(Log.created), desc(Log.id)).limit(1)
    )

    cursor = SystemTimestamp(
        name="pipeline",
        timestamp=latest.created if latest else utcnow(),
        last_log_id=latest.id if latest else None,
    )

    # Saved right away so logs written before next run aren't skipped
    session.add(cursor)
    await session.commit()

    return cursor


async def get_next_logs(
    session: AsyncSession,
    actions: dict,
    cursor: SystemTimestamp,
    limit: int,
    lag: timedelta,
) -> list[Log]:
    # Fresh logs wait in case older ones are still being committed
    query = select(Log).filter(
        Log.log_type.in_(list(actions)),
        Log.created < utcnow() - lag,
    )

    # Logs can share time so id breaks the tie
    if cursor.last_log_id:
        query = query.filter(
            or_(
                Log.created > cursor.timestamp,
                and_(
                    Log.created == cursor.timestamp,
                    Log.id > cursor.last_log_id,
                ),
            )
        )

    else:
        query = query.filter(Log.created > cursor.timestamp)

    logs = await session.scalars(
        query.order_by(Log.created, Log.id).limit(limit)
    )

    return logs.all()


async def save_failure(
    session: AsyncSession, log_id: UUID, action: str, error: Exception
):
    now = utcnow()

    await session.execute(
        insert(SyncFailure)
        .values(
            log_id=log_id,
            action=action,
            error=repr(error),
            created=now,
            updated=now,
        )
        .on_conflict_do_update(
            index_elements=[SyncFailure.log_id, SyncFailure.action],
            set_={
                "attempts": SyncFailure.attempts + 1,
                "error": repr(error),
                "updated": now,
            },
        )
    )


async def process_log(session: AsyncSession, actions: dict, log: Log) -> list:
    log_type, log_id = log.log_type, log.id
    new_failures = []

    for action_func in actions.get(log_type, []):
        try:
            # Savepoint undoes only this action if it fails
            async with session.begin_nested():
                await action_func(session, log)

        except Exception as error:
            # Log is retried on next run when problem goes away by itself
            if is_temporary_error(error):
                raise

            # Alert once when action starts failing and not for every log
            if not await session.scalar(
                select(
                    exists().where(SyncFailure.action == action_func.__name__)
                )
            ):
                new_failures.append((action_func.__name__, error))

            await save_failure(session, log_id, action_func.__name__, error)

    return new_failures


async def process_logs(
    session: AsyncSession,
    actions: dict,
    limit: int = 1000,
    batch_size: int = 100,
    lag: timedelta = timedelta(seconds=10),
) -> int:
    cursor = await get_or_create_cursor(session)
    processed = 0

    while processed < limit:
        logs = await get_next_logs(
            session,
            actions,
            cursor,
            min(batch_size, limit - processed),
            lag,
        )

        if len(logs) == 0:
            break

        for log in logs:
            log_created, log_id = log.created, log.id

            try:
                new_failures = await process_log(session, actions, log)

            except Exception:
                # Cursor stays put and log is tried again on next run
                await session.rollback()
                raise

            cursor.timestamp = log_created
            cursor.last_log_id = log_id

            # Changes made for log and the cursor are saved together
            await session.commit()
            processed += 1

            for action, error in new_failures:
                await send_failure_alert(action, f"log {log_id}", error)

    if processed > 0:
        print(f"Log pipeline: processed {processed} logs")

    return processed
