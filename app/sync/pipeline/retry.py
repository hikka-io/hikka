from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.models import SyncFailure, Log
from .utils import is_temporary_error
from app.utils import utcnow


async def retry_failures(session: AsyncSession, action_funcs: list) -> int:
    funcs_by_name = {
        action_func.__name__: action_func for action_func in action_funcs
    }

    result = await session.execute(
        select(SyncFailure.id, SyncFailure.action, Log)
        .join(Log, Log.id == SyncFailure.log_id)
        .filter(SyncFailure.action.in_(list(funcs_by_name)))
        .order_by(Log.created, Log.id)
    )

    fixed, failed = 0, 0

    for failure_id, action, log in result.all():
        try:
            async with session.begin_nested():
                await funcs_by_name[action](session, log)

        except Exception as error:
            # Retry stops and can be started again once problem is gone
            if is_temporary_error(error):
                await session.rollback()
                raise

            await session.execute(
                update(SyncFailure)
                .filter(SyncFailure.id == failure_id)
                .values(
                    attempts=SyncFailure.attempts + 1,
                    error=repr(error),
                    updated=utcnow(),
                )
            )

            failed += 1

        else:
            await session.execute(
                delete(SyncFailure).filter(SyncFailure.id == failure_id)
            )

            fixed += 1

        await session.commit()

    print(f"Retried sync failures: {fixed} fixed, {failed} still failing")

    return fixed
