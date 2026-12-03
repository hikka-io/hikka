from app.utils import calculate_collection_ranking
from sqlalchemy.ext.asyncio import AsyncSession
from app.service import get_system_timestamp
from app.sync.pipeline import queue_update
from sqlalchemy import select, asc, func
from app.database import sessionmanager
from datetime import datetime
from app import constants
from uuid import UUID

from app.models import (
    CollectionFavourite,
    CollectionComment,
    Collection,
    Log,
)


async def collection_stats(session: AsyncSession, collection: Collection):
    favourite = await session.scalar(
        select(func.count(CollectionFavourite.id)).filter(
            CollectionFavourite.content_id == collection.id,
        )
    )

    comments = await session.scalar(
        select(func.count(CollectionComment.id)).filter(
            CollectionComment.content_id == collection.id,
            CollectionComment.hidden == False,  # noqa: E712
        )
    )

    return favourite, comments, collection.vote_score


async def recalculate_ranking_all(session: AsyncSession):
    collections = await session.scalars(select(Collection))

    for collection in collections:
        favourite, comments, score = await collection_stats(session, collection)

        collection.system_ranking = calculate_collection_ranking(
            score, favourite, comments, collection.created
        )

        print(
            f"Updated collection {collection.title} ranking to {collection.system_ranking}"
        )

        session.add(collection)

    await session.commit()


async def get_log_collection_id(session: AsyncSession, log: Log) -> UUID | None:
    if log.data["content_type"] != constants.CONTENT_COLLECTION:
        return None

    # Comment logs point to the comment and not to its collection
    if log.log_type in [
        constants.LOG_COMMENT_WRITE,
        constants.LOG_COMMENT_HIDE,
    ]:
        return await session.scalar(
            select(CollectionComment.content_id).filter(
                CollectionComment.id == log.target_id
            )
        )

    return log.target_id


async def queue_collection_ranking(session: AsyncSession, log: Log):
    if collection_id := await get_log_collection_id(session, log):
        await queue_update(
            session, constants.SYNC_UPDATE_COLLECTION_RANKING, collection_id
        )


async def rebuild_collection_ranking(
    session: AsyncSession, collection_id: UUID
):
    if not (
        collection := await session.scalar(
            select(Collection).filter(Collection.id == collection_id)
        )
    ):
        return

    favourite, comments, score = await collection_stats(session, collection)

    collection.system_ranking = calculate_collection_ranking(
        score, favourite, comments, collection.created
    )

    session.add(collection)


async def recalculate_ranking(session: AsyncSession):
    # Get system timestamp for latest ranking update
    system_timestamp = await get_system_timestamp(
        session, "ranking", datetime(2024, 1, 13)
    )

    # Get new logs that were created since last update
    logs = await session.scalars(
        select(Log)
        .filter(
            Log.log_type.in_(
                [
                    constants.LOG_FAVOURITE,
                    constants.LOG_FAVOURITE_REMOVE,
                    constants.LOG_COMMENT_WRITE,
                    constants.LOG_COMMENT_HIDE,
                    constants.LOG_VOTE_SET,
                ]
            )
        )
        .filter(Log.created > system_timestamp.timestamp)
        .order_by(asc(Log.created))
    )

    for log in logs:
        # We set timestamp here because after thay it won't be set due to continue
        system_timestamp.timestamp = log.created

        if collection_id := await get_log_collection_id(session, log):
            await rebuild_collection_ranking(session, collection_id)

    await session.commit()


async def update_ranking():
    """Recalculare user generated content ranking from logs"""

    async with sessionmanager.session() as session:
        await recalculate_ranking(session)


async def update_ranking_all():
    """Refresh ranking from logs for all content"""

    async with sessionmanager.session() as session:
        await recalculate_ranking_all(session)
