from app.sync.digests.year_summary import generate_year_summary
from app.database import sessionmanager
from app.utils import get_settings
import asyncio
import sys


async def fix_year_summary(year: int):
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        await generate_year_summary(session, year)

    await sessionmanager.close()

    print(f"Regenerated year summary for {year}")


if __name__ == "__main__":
    asyncio.run(fix_year_summary(int(sys.argv[1])))
