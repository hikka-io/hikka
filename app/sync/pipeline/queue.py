from sqlalchemy import select, delete, update, exists, or_
from .utils import is_temporary_error, send_failure_alert
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import SyncUpdate
from datetime import timedelta
from app.utils import utcnow
from uuid import UUID


async def queue_update(session: AsyncSession, name: str, key: UUID | str):
    now = utcnow()

    await session.execute(
        insert(SyncUpdate)
        .values(name=name, key=str(key), created=now, updated=now)
        .on_conflict_do_update(
            index_elements=[SyncUpdate.name, SyncUpdate.key],
            set_={"version": SyncUpdate.version + 1, "updated": now},
        )
    )


async def run_updates(
    session: AsyncSession, name: str, rebuild_func, limit: int = 100
) -> int:
    now = utcnow()

    entries = await session.execute(
        select(
            SyncUpdate.id,
            SyncUpdate.key,
            SyncUpdate.version,
            SyncUpdate.attempts,
        )
        .filter(
            SyncUpdate.name == name,
            or_(
                SyncUpdate.retry_after.is_(None),
                SyncUpdate.retry_after <= now,
            ),
        )
        .order_by(SyncUpdate.created)
        .limit(limit)
    )

    done = 0

    for entry in entries.all():
        try:
            await rebuild_func(session, entry.key)

            # Key queued again during rebuild has new version and stays
            result = await session.execute(
                delete(SyncUpdate).filter(
                    SyncUpdate.id == entry.id,
                    SyncUpdate.version == entry.version,
                )
            )

            # Old failures don't count once rebuild worked
            if result.rowcount == 0:
                await session.execute(
                    update(SyncUpdate)
                    .filter(SyncUpdate.id == entry.id)
                    .values(attempts=0, error=None, retry_after=None)
                )

            await session.commit()
            done += 1

        except Exception as error:
            await session.rollback()

            if is_temporary_error(error):
                raise

            attempts = entry.attempts + 1

            # Retry delay doubles from 1 minute and stops at 6 hours
            delay = timedelta(minutes=min(2 ** (attempts - 1), 360))

            # Alert once when job starts failing and not for every key
            first_failure = entry.attempts == 0 and not await session.scalar(
                select(
                    exists().where(
                        SyncUpdate.name == name,
                        SyncUpdate.attempts > 0,
                    )
                )
            )

            await session.execute(
                update(SyncUpdate)
                .filter(SyncUpdate.id == entry.id)
                .values(
                    retry_after=utcnow() + delay,
                    error=repr(error),
                    attempts=attempts,
                    updated=utcnow(),
                )
            )

            await session.commit()

            if first_failure:
                await send_failure_alert(name, f"key {entry.key}", error)

    if done > 0:
        print(f"Update queue: rebuilt {done} {name} keys")

    return done
