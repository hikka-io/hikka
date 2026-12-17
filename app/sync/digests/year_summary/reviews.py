from sqlalchemy.ext.asyncio import AsyncSession
from . import constants as summary_constants
from .community import visible_comment
from app.models import Comment, Review
from datetime import datetime
from sqlalchemy import select


async def fetch_reviews(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    result = await session.execute(
        select(
            Review.content_type,
            Review.recommended,
            Review.content_id,
            Review.author_id,
        )
        .join(Comment, Comment.id == Review.comment_id)
        .filter(
            Review.author_id.in_(user_ids),
            Review.created >= start,
            Review.created < end,
            *visible_comment(Comment),
        )
        .order_by(Review.created.asc(), Review.id.asc())
    )

    reviews = {}

    for entry in result:
        reviews.setdefault(str(entry.author_id), []).append(
            {
                "title_key": (entry.content_type, str(entry.content_id)),
                "recommended": entry.recommended,
            }
        )

    return reviews


# Recommended title whose score went down most in year
def find_odd_review(reviews, changed):
    odd = None

    for review in reviews:
        change = changed.get(review["title_key"])

        if review["recommended"] != summary_constants.RECOMMENDED or not change:
            continue

        drop = change["old"] - change["new"]

        if drop > 0 and (odd is None or drop > odd["was"] - odd["score"]):
            odd = {
                "title": change["title"],
                "score": change["new"],
                "was": change["old"],
            }

    return odd


def summarize_reviews(reviews, changed):
    if not reviews:
        return {}

    verdicts = {
        verdict: sum(
            1 for review in reviews if review["recommended"] == verdict
        )
        for verdict in summary_constants.REVIEW_VERDICTS
    }

    if odd := find_odd_review(reviews, changed):
        verdicts["odd"] = odd

    return verdicts
