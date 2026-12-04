from app.service import insert_or_skip, create_log
from sqlalchemy.ext.asyncio import AsyncSession
from .schemas import ContentTypeEnum
from sqlalchemy import select, func
from app.utils import utcnow
from app import constants

from app.models import (
    CollectionVote,
    CommentVote,
    ArticleVote,
    Collection,
    Comment,
    User,
    Vote,
)


content_type_to_vote_class = {
    constants.CONTENT_COLLECTION: CollectionVote,
    constants.CONTENT_COMMENT: CommentVote,
    constants.CONTENT_ARTICLE: ArticleVote,
}


async def get_vote(
    session: AsyncSession,
    content_type: ContentTypeEnum,
    content: Collection | Comment,
    user: User,
) -> Vote | None:
    vote_model = content_type_to_vote_class[content_type]
    return await session.scalar(
        select(vote_model).filter(
            vote_model.content_id == content.id,
            vote_model.user == user,
        )
    )


async def set_vote(
    session: AsyncSession,
    content_type: ContentTypeEnum,
    content: Collection | Comment,
    user: User,
    user_score: int,
) -> CommentVote:
    vote_model = content_type_to_vote_class[content_type]
    now = utcnow()

    vote = await get_vote(session, content_type, content, user)

    # Same score again changes nothing and isn't logged
    if vote and vote.score == user_score:
        return vote

    # Create vote record if missing, parallel requests may get here
    # at the same time so unique index decides which one creates it
    if not vote:
        vote = await insert_or_skip(
            session,
            vote_model,
            [
                vote_model.content_type,
                vote_model.content_id,
                vote_model.user_id,
            ],
            {
                "content_type": content_type,
                "content_id": content.id,
                "score": user_score,
                "user_id": user.id,
                "created": now,
                "updated": now,
            },
        ) or await get_vote(session, content_type, content, user)

    vote.updated = now
    vote.score = user_score

    session.add(vote)

    # Calculate and update vote score if content supports it
    if hasattr(content, "vote_score"):
        old_score = content.vote_score
        content.vote_score = await session.scalar(
            select(func.sum(vote_model.score)).filter(
                vote_model.content == content
            )
        )
        new_score = content.vote_score

        session.add(content)

        await create_log(
            session,
            constants.LOG_VOTE_SET,
            user,
            content.id,
            {
                "content_type": content_type,
                "user_score": user_score,
                "old_score": old_score,
                "new_score": new_score,
            },
        )

        await session.commit()

    return vote
