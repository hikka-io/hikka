from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Review, Log
from sqlalchemy import select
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
