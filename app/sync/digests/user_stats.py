from app.sync.pipeline import queue_update, run_updates
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import sessionmanager
from sqlalchemy import select, func
from .utils import save_digests
from app import constants
from uuid import UUID

from app.models import (
    Favourite,
    Comment,
    Review,
    Edit,
    Log,
)


async def get_user_stats_data(session: AsyncSession, user_id: UUID) -> dict:
    edits_count = await session.scalar(
        select(func.count(Edit.id)).filter(Edit.author_id == user_id)
    )

    comments_count = await session.scalar(
        select(func.count(Comment.id)).filter(
            Comment.author_id == user_id,
            Comment.private == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
            Comment.hidden == False,  # noqa: E712
        )
    )

    reviews_count = await session.scalar(
        select(func.count(Review.id)).filter(
            Review.author_id == user_id,
        )
    )

    favourites = await session.execute(
        select(
            Favourite.content_type,
            func.count(Favourite.id).label("count"),
        )
        .filter(
            Favourite.user_id == user_id,
            Favourite.deleted == False,  # noqa: E712
        )
        .group_by(Favourite.content_type)
    )

    favourites_count = {entry.content_type: entry.count for entry in favourites}

    return {
        "favourites_count": favourites_count,
        "comments_count": comments_count,
        "reviews_count": reviews_count,
        "edits_count": edits_count,
    }


async def queue_user_stats(session: AsyncSession, log: Log):
    user_id = log.user_id

    # Hidden comment changes stats of its author and not whoever hid it
    if log.log_type == constants.LOG_COMMENT_HIDE:
        user_id = await session.scalar(
            select(Comment.author_id).filter(Comment.id == log.target_id)
        )

    if user_id:
        await queue_update(session, constants.SYNC_UPDATE_USER_STATS, user_id)


async def rebuild_user_stats(session: AsyncSession, user_id: UUID):
    await save_digests(
        session,
        constants.DIGEST_USER_STATS,
        {user_id: await get_user_stats_data(session, user_id)},
    )


async def digest_user_stats():
    async with sessionmanager.session() as session:
        await run_updates(
            session, constants.SYNC_UPDATE_USER_STATS, rebuild_user_stats
        )
