from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models import User, Log
from datetime import timedelta
from app.utils import utcnow


async def is_rate_limited(
    session: AsyncSession,
    user: User,
    log_type: str,
    limit: int,
    period: timedelta,
    exempt_roles: list = [],
    filters: list = [],
) -> bool:
    if user.role in exempt_roles:
        return False

    count = await session.scalar(
        select(func.count(Log.id)).filter(
            Log.log_type == log_type,
            Log.created > utcnow() - period,
            Log.user == user,
            *filters,
        )
    )

    return count >= limit
