from sqlalchemy import select, distinct, case, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.sync.pipeline import queue_update
from datetime import datetime, timedelta
from app.database import sessionmanager
from collections import defaultdict
from .utils import save_digests
from app.models import Log
from app.utils import utcnow
from app import constants
from uuid import UUID


def get_activity_query():
    min_date = utcnow().date() - timedelta(days=364)
    spam_types = [constants.LOG_FAVOURITE, constants.LOG_FOLLOW]

    return (
        select(
            Log.user_id,
            func.date(Log.created).label("day"),
            (
                func.count(
                    distinct(
                        case(
                            (Log.log_type.in_(spam_types), Log.target_id),
                        )
                    )
                )
                + func.count(
                    case(
                        (Log.log_type.not_in(spam_types), Log.id),
                    )
                )
            ).label("actions"),
        )
        .filter(
            Log.log_type.in_(
                [
                    constants.LOG_FAVOURITE,
                    constants.LOG_COMMENT_WRITE,
                    constants.LOG_FOLLOW,
                    constants.LOG_EDIT_CREATE,
                    constants.LOG_WATCH_CREATE,
                    constants.LOG_WATCH_UPDATE,
                    constants.LOG_READ_CREATE,
                    constants.LOG_READ_UPDATE,
                    constants.LOG_COLLECTION_CREATE,
                    constants.LOG_ARTICLE_CREATE,
                ]
            ),
            Log.created >= min_date,
        )
        .group_by(Log.user_id, func.date(Log.created))
        .order_by(func.date(Log.created))
    )


def activity_entry(row) -> dict:
    return {
        "timestamp": int(
            datetime.combine(row.day, datetime.min.time()).timestamp()
        ),
        "actions": row.actions,
    }


async def queue_activity(session: AsyncSession, log: Log):
    if log.user_id:
        await queue_update(session, constants.SYNC_UPDATE_ACTIVITY, log.user_id)


async def rebuild_activity(session: AsyncSession, user_id: UUID):
    rows = await session.execute(
        get_activity_query().filter(Log.user_id == user_id)
    )

    await save_digests(
        session,
        constants.DIGEST_ACTIVITY,
        {user_id: [activity_entry(row) for row in rows]},
    )


async def generate_activity(session):
    rows = await session.execute(get_activity_query())

    result = defaultdict(list)

    for row in rows:
        result[row.user_id].append(activity_entry(row))

    await save_digests(session, constants.DIGEST_ACTIVITY, result)

    print(f"Updated activity digests for {len(result)} users")

    await session.commit()


async def digest_activity():
    async with sessionmanager.session() as session:
        await generate_activity(session)
