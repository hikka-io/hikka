from app.sync.pipeline import queue_update, run_updates
from sqlalchemy import select, distinct, case, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
from app.database import sessionmanager
from .utils import save_digests
from app.utils import utcnow
from app.models import Log
from app import constants
from uuid import UUID


async def queue_activity(session: AsyncSession, log: Log):
    if log.user_id:
        await queue_update(session, constants.SYNC_UPDATE_ACTIVITY, log.user_id)


async def rebuild_activity(session: AsyncSession, user_id: UUID):
    min_date = utcnow().date() - timedelta(days=364)
    spam_types = [constants.LOG_FAVOURITE, constants.LOG_FOLLOW]

    result = await session.execute(
        select(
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
                    constants.LOG_EDIT_ACCEPT_AUTO,
                    constants.LOG_WATCH_CREATE,
                    constants.LOG_WATCH_UPDATE,
                    constants.LOG_READ_CREATE,
                    constants.LOG_READ_UPDATE,
                    constants.LOG_COLLECTION_CREATE,
                    constants.LOG_ARTICLE_CREATE,
                ]
            ),
            Log.user_id == user_id,
            Log.created >= min_date,
        )
        .group_by(func.date(Log.created))
        .order_by(func.date(Log.created))
    )

    activity = [
        {
            "timestamp": int(
                datetime.combine(entry.day, datetime.min.time()).timestamp()
            ),
            "actions": entry.actions,
        }
        for entry in result
    ]

    await save_digests(session, constants.DIGEST_ACTIVITY, {user_id: activity})


async def digest_activity():
    async with sessionmanager.session() as session:
        await run_updates(
            session, constants.SYNC_UPDATE_ACTIVITY, rebuild_activity
        )
