from app.sync.digests.utils import DateTimeEncoder
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from .generator import YearStatsGenerator
from app.common.utils import kyiv_to_utc
from datetime import datetime, timedelta
from app.database import sessionmanager
from app.models import Digest
from app.utils import utcnow
import json


async def generate_year_summary(session: AsyncSession, year: int):
    start = kyiv_to_utc(datetime(year, 1, 1))
    end = kyiv_to_utc(datetime(year + 1, 1, 1))
    digest_name = f"year-summary-{year}"
    now = utcnow()

    generator = YearStatsGenerator(session, start, end)
    result = await generator.calculate()

    for user_id in result:
        data = json.loads(json.dumps(result[user_id], cls=DateTimeEncoder))

        await session.execute(
            insert(Digest)
            .values(
                name=digest_name,
                user_id=user_id,
                created=now,
                updated=now,
                data=data,
            )
            .on_conflict_do_update(
                index_elements=[Digest.user_id, Digest.name],
                set_={
                    "updated": now,
                    "data": data,
                },
            )
        )

    await session.commit()


async def digest_year_summary():
    year = 2026

    # We should stop generating after 1 day of end period
    if utcnow() > kyiv_to_utc(datetime(year + 1, 1, 1)) + timedelta(days=1):
        return

    async with sessionmanager.session() as session:
        await generate_year_summary(session, year)
