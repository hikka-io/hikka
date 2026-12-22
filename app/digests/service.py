from app.models import ContainerComment, Digest, User
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlalchemy import select, update


async def get_digest(
    session: AsyncSession, name: str, user: User
) -> Digest | None:
    return await session.scalar(
        select(Digest)
        .filter(
            Digest.user == user,
            Digest.name == name,
        )
        .options(joinedload(Digest.container))
    )


async def set_privacy(session: AsyncSession, digest: Digest, private: bool):
    digest.private = private

    # Comments follow privacy of digest same as with collections
    if digest.container:
        await session.execute(
            update(ContainerComment)
            .filter(ContainerComment.content_id == digest.container.id)
            .values(private=private)
        )

    return digest
