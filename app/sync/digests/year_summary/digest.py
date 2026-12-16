from app.sync.digests.utils import DateTimeEncoder, save_digests
from app.common.utils import kyiv_to_utc, utc_to_kyiv
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from .generator import YearStatsGenerator
from app.database import sessionmanager
from app.models import SystemTimestamp
from sqlalchemy import select
from datetime import datetime
from app.utils import utcnow
import json


def digest_name(year):
    return f"year-summary-{year}"


async def generate_year_summary(session: AsyncSession, year: int):
    start = kyiv_to_utc(datetime(year, 1, 1))
    end = kyiv_to_utc(datetime(year + 1, 1, 1))

    generator = YearStatsGenerator(session, start, end)
    result = await generator.calculate()

    digests = {
        user_id: json.loads(json.dumps(stats, cls=DateTimeEncoder))
        for user_id, stats in result.items()
    }

    await save_digests(session, digest_name(year), digests)
    await session.commit()


# Previews every night of December, first run in January is final
def summary_year(now):
    kyiv_now = utc_to_kyiv(now)

    if kyiv_now.month == 12:
        return kyiv_now.year

    if kyiv_now.month == 1:
        return kyiv_now.year - 1

    return None


# Marker of final run shares name with year's digests
async def is_frozen(session: AsyncSession, year: int):
    frozen = await session.scalar(
        select(SystemTimestamp.id).filter(
            SystemTimestamp.name == digest_name(year)
        )
    )

    return frozen is not None


async def freeze_year_summary(session: AsyncSession, year: int):
    await session.execute(
        insert(SystemTimestamp)
        .values(name=digest_name(year), timestamp=utcnow())
        .on_conflict_do_nothing(index_elements=[SystemTimestamp.name])
    )

    await session.commit()


async def digest_year_summary():
    now = utcnow()

    if not (year := summary_year(now)):
        return

    async with sessionmanager.session() as session:
        if await is_frozen(session, year):
            return

        await generate_year_summary(session, year)

        # Lists are current state so later runs would drift from year end
        if now >= kyiv_to_utc(datetime(year + 1, 1, 1)):
            await freeze_year_summary(session, year)
