from sqlalchemy.ext.asyncio import AsyncSession
from . import constants as summary_constants
from app.models import History, Favourite
from sqlalchemy import select, tuple_
from datetime import datetime


# Favourites among titles from period history, by user and content type
async def fetch_favourites(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    result = await session.execute(
        select(
            Favourite.user_id,
            Favourite.content_type,
            Favourite.content_id,
        ).filter(
            Favourite.user_id.in_(user_ids),
            Favourite.deleted == False,  # noqa: E712
            Favourite.content_type.in_(
                list(summary_constants.CONTENT_TYPES.values())
            ),
            tuple_(Favourite.user_id, Favourite.content_id).in_(
                select(History.user_id, History.target_id).filter(
                    History.user_id.in_(user_ids),
                    History.created >= start,
                    History.created < end,
                    History.history_type.in_(
                        list(summary_constants.CONTENT_TYPES)
                    ),
                )
            ),
        )
    )

    favourites = {}

    for entry in result:
        user_favourites = favourites.setdefault(
            str(entry.user_id),
            {
                content_type: set()
                for content_type in summary_constants.CONTENT_TYPES.values()
            },
        )

        user_favourites[entry.content_type].add(str(entry.content_id))

    return favourites
