from app.common.service.flags import add_user_flag, remove_user_flag
from app.models import ContainerComment, Digest, User
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlalchemy import select, update
from app import constants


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

    # This rule is specific to 2026 summary
    if digest.name == "year-summary-2026":
        if private:
            await remove_user_flag(session, [digest.user_id], digest.name)
        else:
            await add_user_flag(session, digest.user_id, digest.name)

    return digest
