from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update
from app.models import User
from uuid import UUID


def flags_without(flag: str):
    return User.flags.op("-")(flag)


# Updated in database since flags of the same user can change in parallel
async def add_user_flag(session: AsyncSession, user_id: UUID, flag: str):
    await session.execute(
        update(User)
        .filter(User.id == user_id)
        .values(flags=flags_without(flag).concat([flag]))
    )


async def remove_user_flag(
    session: AsyncSession, user_ids: list[UUID], flag: str
):
    await session.execute(
        update(User)
        .filter(User.id.in_(user_ids))
        .values(flags=flags_without(flag))
    )
