from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime
from app import constants

from app.models import (
    Collection,
    Article,
    Comment,
    History,
    Edit,
)


def categorize_percentile(percentile: float) -> float:
    if percentile >= 0.999:
        return 0.1
    elif percentile >= 0.99:
        return 1
    elif percentile >= 0.90:
        return 10
    elif percentile >= 0.50:
        return 50
    return None


async def fetch_contributions(
    session: AsyncSession, start: datetime, end: datetime
):
    contributions = {}

    user_ids_subquery = select(History.user_id).filter(
        History.created >= start,
        History.created < end,
        History.history_type.in_(
            [
                constants.HISTORY_WATCH,
                constants.HISTORY_READ_MANGA,
                constants.HISTORY_READ_NOVEL,
            ]
        ),
    )

    comments = await session.execute(
        select(
            Comment.author_id,
            func.count(Comment.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Comment.id))
            .label("percentile"),
        )
        .filter(
            Comment.author_id.in_(user_ids_subquery),
            Comment.created >= start,
            Comment.created < end,
            Comment.private == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
            Comment.hidden == False,  # noqa: E712
        )
        .group_by(Comment.author_id)
    )

    for entry in comments:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "comments_count": entry.cnt,
                "comments_percentile": categorize_percentile(entry.percentile),
            }
        )

    articles = await session.execute(
        select(
            Article.author_id,
            func.count(Article.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Article.id))
            .label("percentile"),
        )
        .filter(
            Article.author_id.in_(user_ids_subquery),
            Article.created >= start,
            Article.created < end,
            Article.deleted == False,  # noqa: E712
            Article.draft == False,  # noqa: E712
        )
        .group_by(Article.author_id)
    )

    for entry in articles:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "articles_count": entry.cnt,
                "articles_percentile": categorize_percentile(entry.percentile),
            }
        )

    collections = await session.execute(
        select(
            Collection.author_id,
            func.count(Collection.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Collection.id))
            .label("percentile"),
        )
        .filter(
            Collection.author_id.in_(user_ids_subquery),
            Collection.visibility == constants.COLLECTION_PUBLIC,
            Collection.created >= start,
            Collection.created < end,
            Collection.deleted == False,  # noqa: E712
        )
        .group_by(Collection.author_id)
    )

    for entry in collections:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "collections_count": entry.cnt,
                "collections_percentile": categorize_percentile(
                    entry.percentile
                ),
            }
        )

    edits = await session.execute(
        select(
            Edit.author_id,
            func.count(Edit.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Edit.id))
            .label("percentile"),
        )
        .filter(
            Edit.author_id.in_(user_ids_subquery),
            Edit.status == constants.EDIT_ACCEPTED,
            Edit.created >= start,
            Edit.created < end,
        )
        .group_by(Edit.author_id)
    )

    for entry in edits:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "edits_count": entry.cnt,
                "edits_percentile": categorize_percentile(entry.percentile),
            }
        )

    return contributions
