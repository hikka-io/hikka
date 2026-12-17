from app.database import sessionmanager
from sqlalchemy import select, func
from app.utils import get_settings
from app.models import Digest
import argparse
import asyncio
import time

from app.sync.digests.year_summary.digest import (
    generate_year_summary,
    digest_name,
    is_frozen,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate year summary digests for every reader of year"
    )

    parser.add_argument("year", type=int)

    # Lists are current state, rebuild after freeze mixes in later changes
    parser.add_argument(
        "--force",
        action="store_true",
        help="rebuild year even after its final run froze it",
    )

    return parser.parse_args()


async def run_year_summary(year, force):
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        if await is_frozen(session, year) and not force:
            print(f"{digest_name(year)} is frozen, pass --force to rebuild it")

        else:
            started = time.time()

            await generate_year_summary(session, year)

            count = await session.scalar(
                select(func.count(Digest.id)).filter(
                    Digest.name == digest_name(year)
                )
            )

            print(
                f"{digest_name(year)}: {count} digests"
                f" in {time.time() - started:.0f}s"
            )

    await sessionmanager.close()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(run_year_summary(args.year, args.force))
