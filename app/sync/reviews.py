from app.models import AnimeWatch, Review, Read, Log
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from app import constants


async def update_review_score(session: AsyncSession, log: Log):
    if log.log_type in [constants.LOG_WATCH_DELETE, constants.LOG_READ_DELETE]:
        score = 0

    elif "score" in log.data["after"]:
        score = log.data["after"]["score"]

    else:
        return

    # Here we assume this is anime if log don't have content type
    # It may bite us in the ass later on but why not
    content_type = log.data.get("content_type", constants.CONTENT_ANIME)

    if review := await session.scalar(
        select(Review).filter(
            Review.content_type == content_type,
            Review.content_id == log.target_id,
            Review.author_id == log.user_id,
        )
    ):
        review.score = score


async def refresh_review_scores(session: AsyncSession, log: Log):
    # Imports and list deletes change many entries under one log
    if log.log_type in [
        constants.LOG_SETTINGS_IMPORT_WATCH,
        constants.LOG_SETTINGS_WATCH_DELETE,
    ]:
        content_types = [constants.CONTENT_ANIME]

    elif log.log_type == constants.LOG_SETTINGS_READ_DELETE:
        content_types = [log.data["content_type"]]

    else:
        content_types = [constants.CONTENT_MANGA, constants.CONTENT_NOVEL]

    for content_type in content_types:
        if content_type == constants.CONTENT_ANIME:
            list_score = select(AnimeWatch.score).filter(
                AnimeWatch.anime_id == Review.content_id,
                AnimeWatch.user_id == Review.author_id,
            )

        else:
            list_score = select(Read.score).filter(
                Read.content_type == content_type,
                Read.content_id == Review.content_id,
                Read.user_id == Review.author_id,
            )

        # Titles no longer in the list score 0 like a single delete
        await session.execute(
            update(Review)
            .filter(
                Review.content_type == content_type,
                Review.author_id == log.user_id,
            )
            .values(score=func.coalesce(list_score.scalar_subquery(), 0))
            .execution_options(synchronize_session=False)
        )
