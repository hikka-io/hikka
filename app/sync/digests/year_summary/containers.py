from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, and_
from app.utils import utcnow
from app import constants

from app.models import (
    CommentContainer,
    ContainerComment,
    Digest,
    User,
)


def container_info(year, username):
    return {
        "data": {"username": username, "year": year},
        "title": f"Підсумки {year} року / {username}",
    }


# Container outlives its digest so user gets same comments back
async def save_containers(session: AsyncSession, name: str, year, user_ids):
    now = utcnow()

    users = await session.execute(
        select(User.id, User.username).filter(User.id.in_(user_ids))
    )

    values = [
        {
            "container_type": constants.CONTAINER_YEAR_SUMMARY,
            "user_id": entry.id,
            "created": now,
            "updated": now,
            "name": name,
            **container_info(year, entry.username),
        }
        for entry in users
    ]

    await session.execute(
        insert(CommentContainer)
        .values(values)
        .on_conflict_do_nothing(
            index_elements=[CommentContainer.user_id, CommentContainer.name],
        )
    )


# Deleted summary counts as private because that's how it comes back
async def update_comments_privacy(session: AsyncSession, name: str):
    containers = (
        select(
            CommentContainer.id,
            func.coalesce(Digest.private, True).label("private"),
        )
        .outerjoin(
            Digest,
            and_(
                Digest.user_id == CommentContainer.user_id,
                Digest.name == CommentContainer.name,
            ),
        )
        .filter(
            CommentContainer.container_type == constants.CONTAINER_YEAR_SUMMARY,
            CommentContainer.name == name,
        )
        .subquery()
    )

    await session.execute(
        update(ContainerComment)
        .filter(
            ContainerComment.content_id == containers.c.id,
            ContainerComment.private != containers.c.private,
        )
        .values(private=containers.c.private)
    )


# Owners can change username long after their summary is frozen
async def update_container_titles(session: AsyncSession):
    result = await session.execute(
        select(CommentContainer, User.username)
        .join(User, User.id == CommentContainer.user_id)
        .filter(
            CommentContainer.container_type == constants.CONTAINER_YEAR_SUMMARY,
            CommentContainer.data["username"].astext != User.username,
        )
    )

    for container, username in result.all():
        info = container_info(container.data["year"], username)

        container.updated = utcnow()
        container.title = info["title"]
        container.data = info["data"]

        # Comments keep their own copy of title for feed and comment lists
        preview = {"container_data": info["data"], "title": info["title"]}

        await session.execute(
            update(ContainerComment)
            .filter(ContainerComment.content_id == container.id)
            .values(preview=ContainerComment.preview.concat(preview))
        )

    await session.commit()
