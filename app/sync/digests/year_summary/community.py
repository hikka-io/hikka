from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from . import constants as summary_constants
from sqlalchemy.orm import aliased
from collections import Counter
from datetime import datetime
from app import constants

from app.models import (
    CommentVote,
    Collection,
    Article,
    Comment,
    Follow,
    User,
    Log,
)


# Public comments nobody hid or deleted
def visible_comment(comment):
    return [
        comment.private == False,  # noqa: E712
        comment.deleted == False,  # noqa: E712
        comment.hidden == False,  # noqa: E712
    ]


def comment_content(content_type, preview):
    return {
        "content_type": content_type,
        "slug": preview.get("slug"),
        "title": preview.get("title"),
        "image": preview.get("image"),
    }


# Most voted comment written in year, earlier one wins ties
async def fetch_top_comments(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    result = await session.execute(
        select(
            Comment.author_id,
            Comment.content_type,
            Comment.total_replies,
            Comment.vote_score,
            Comment.created,
            Comment.preview,
            Comment.text,
        )
        .distinct(Comment.author_id)
        .filter(
            Comment.author_id.in_(user_ids),
            Comment.created >= start,
            Comment.created < end,
            Comment.vote_score > 0,
            *visible_comment(Comment),
        )
        .order_by(
            Comment.author_id.asc(),
            Comment.vote_score.desc(),
            Comment.created.asc(),
        )
    )

    return {
        str(entry.author_id): {
            "text": entry.text,
            "content": comment_content(entry.content_type, entry.preview),
            "created": entry.created,
            "votes": entry.vote_score,
            "replies": entry.total_replies,
        }
        for entry in result
    }


# Votes from others on comments written in year, by Kyiv month
async def fetch_votes_received(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    month = func.extract(
        "month",
        func.timezone("Europe/Kyiv", func.timezone("UTC", CommentVote.created)),
    ).label("month")

    result = await session.execute(
        select(
            Comment.author_id,
            month,
            func.sum(CommentVote.score).label("score"),
        )
        .join(Comment, Comment.id == CommentVote.content_id)
        .filter(
            Comment.author_id.in_(user_ids),
            Comment.created >= start,
            Comment.created < end,
            CommentVote.created >= start,
            CommentVote.created < end,
            CommentVote.user_id != Comment.author_id,
            *visible_comment(Comment),
        )
        .group_by(Comment.author_id, month)
    )

    received = {}

    for entry in result:
        by_month = received.setdefault(str(entry.author_id), [0] * 12)
        by_month[int(entry.month) - 1] += entry.score

    return received


# Content voted on in year, changed vote counts once by its last value
async def fetch_votes_given(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    author_id = func.coalesce(
        Comment.author_id, Article.author_id, Collection.author_id
    )

    result = await session.execute(
        select(
            Log.user_id,
            Log.target_id,
            Log.data["user_score"].as_integer().label("score"),
        )
        .outerjoin(Comment, Comment.id == Log.target_id)
        .outerjoin(Article, Article.id == Log.target_id)
        .outerjoin(Collection, Collection.id == Log.target_id)
        .filter(
            Log.user_id.in_(user_ids),
            Log.created >= start,
            Log.created < end,
            Log.log_type == constants.LOG_VOTE_SET,
            author_id.is_distinct_from(Log.user_id),
        )
        .order_by(Log.created.asc(), Log.id.asc())
    )

    last_votes = {}

    for entry in result:
        last_votes[(str(entry.user_id), entry.target_id)] = entry.score

    given = {}

    for (user_ref, target_id), score in last_votes.items():
        if score:
            given[user_ref] = given.get(user_ref, 0) + 1

    return given


# Followers gained in year, mutual ones are followed back
async def fetch_follows(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    follow_back = aliased(Follow)

    result = await session.execute(
        select(
            Follow.followed_user_id,
            func.count(Follow.id).label("new"),
            func.count(follow_back.id).label("mutual"),
        )
        .outerjoin(
            follow_back,
            and_(
                follow_back.user_id == Follow.followed_user_id,
                follow_back.followed_user_id == Follow.user_id,
            ),
        )
        .filter(
            Follow.followed_user_id.in_(user_ids),
            Follow.created >= start,
            Follow.created < end,
        )
        .group_by(Follow.followed_user_id)
    )

    return {
        str(entry.followed_user_id): {
            "new": entry.new,
            "mutual": entry.mutual,
        }
        for entry in result
    }


# Replies written in year with author of comment they answer
async def fetch_replies(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    parent = aliased(Comment)
    parent_path = func.subpath(Comment.path, 0, func.nlevel(Comment.path) - 1)

    result = await session.execute(
        select(
            parent.author_id.label("parent_author_id"),
            Comment.content_type,
            Comment.content_id,
            Comment.author_id,
            Comment.preview,
        )
        .join(parent, parent.path == parent_path)
        .filter(
            or_(
                Comment.author_id.in_(user_ids),
                parent.author_id.in_(user_ids),
            ),
            Comment.author_id != parent.author_id,
            Comment.created >= start,
            Comment.created < end,
            *visible_comment(Comment),
        )
        .order_by(Comment.created.asc(), Comment.id.asc())
    )

    return list(result)


# Replies both ways per pair of users and content they reply under
def count_partners(replies, user_refs):
    partners = {}

    for entry in replies:
        content_key = (entry.content_type, entry.content_id)

        for user_id, partner_id in [
            (entry.author_id, entry.parent_author_id),
            (entry.parent_author_id, entry.author_id),
        ]:
            if str(user_id) not in user_refs:
                continue

            partner = partners.setdefault(str(user_id), {}).setdefault(
                partner_id, {"replies": 0, "contents": Counter()}
            )

            partner["replies"] += 1
            partner["contents"][content_key] += 1

    return partners


async def fetch_partner_users(session: AsyncSession, partner_ids):
    result = await session.scalars(
        select(User).filter(
            User.id.in_(partner_ids),
            User.role != constants.ROLE_DELETED,
        )
    )

    return {user.id: user for user in result}


# People user replied to or got replies from most, ties keep first exchange
async def fetch_partners(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    replies = await fetch_replies(session, user_ids, start, end)
    partners = count_partners(replies, {str(user_id) for user_id in user_ids})

    contents = {
        (entry.content_type, entry.content_id): comment_content(
            entry.content_type, entry.preview
        )
        for entry in replies
    }

    users = await fetch_partner_users(
        session,
        {
            partner_id
            for user_partners in partners.values()
            for partner_id in user_partners
        },
    )

    top_partners = {}

    for user_ref, user_partners in partners.items():
        ranked = sorted(
            [
                (partner_id, partner)
                for partner_id, partner in user_partners.items()
                if partner_id in users
            ],
            key=lambda item: -item[1]["replies"],
        )

        top_partners[user_ref] = [
            {
                "username": users[partner_id].username,
                "avatar": users[partner_id].avatar,
                "replies": partner["replies"],
                "content": contents[partner["contents"].most_common(1)[0][0]],
            }
            for partner_id, partner in ranked[
                : summary_constants.PARTNERS_LIMIT
            ]
        ]

    return top_partners


def summarize_community(user):
    community = {}
    received = user["votes_received"]

    if user["comment"]:
        community["comment"] = user["comment"]

    if any(received) or user["votes_given"]:
        community["votes"] = {
            "received": sum(received),
            "given": user["votes_given"],
            "received_by_month": received,
        }

    if user["follows"]:
        community["follows"] = user["follows"]

    if user["partners"]:
        community["partners"] = user["partners"]

    return community
