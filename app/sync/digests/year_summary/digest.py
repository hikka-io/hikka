from app.sync.digests.utils import DateTimeEncoder, save_digests
from app.common.service.flags import remove_user_flag
from app.common.utils import kyiv_to_utc, utc_to_kyiv
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import SystemTimestamp, Digest
from . import constants as summary_constants
from .generator import YearStatsGenerator
from app.database import sessionmanager
from app.utils import chunkify, utcnow
from sqlalchemy import select, delete
from datetime import datetime
from app import constants
import json

from .containers import (
    update_comments_privacy,
    update_container_titles,
    save_containers,
)


def digest_name(year):
    return f"{constants.DIGEST_YEAR_SUMMARY}-{year}"


# Preview of user who stopped being reader would outlive final run
async def delete_stale_digests(session: AsyncSession, year: int, user_refs):
    existing = await session.scalars(
        select(Digest.user_id).filter(Digest.name == digest_name(year))
    )

    stale = [user_id for user_id in existing if str(user_id) not in user_refs]

    if stale:
        await session.execute(
            delete(Digest).filter(
                Digest.name == digest_name(year),
                Digest.user_id.in_(stale),
            )
        )

        await remove_user_flag(session, stale, digest_name(year))


async def generate_year_summary(session: AsyncSession, year: int):
    start = kyiv_to_utc(datetime(year, 1, 1))
    end = kyiv_to_utc(datetime(year + 1, 1, 1))

    generator = YearStatsGenerator(session, start, end)
    result = await generator.calculate()
    user_refs = set(result)

    # Encoding every digest at once would hold second copy of whole year
    for user_ids in chunkify(list(result), summary_constants.SAVE_BATCH_SIZE):
        digests = {
            user_id: json.loads(
                json.dumps(result.pop(user_id), cls=DateTimeEncoder)
            )
            for user_id in user_ids
        }

        await save_digests(session, digest_name(year), digests)
        await save_containers(session, digest_name(year), year, user_ids)

    await delete_stale_digests(session, year, user_refs)
    await update_comments_privacy(session, digest_name(year))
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

    async with sessionmanager.session() as session:
        await update_container_titles(session)

        if not (year := summary_year(now)):
            return

        if await is_frozen(session, year):
            return

        await generate_year_summary(session, year)

        # Lists are current state so later runs would drift from year end
        if now >= kyiv_to_utc(datetime(year + 1, 1, 1)):
            await freeze_year_summary(session, year)
