from app.common.service.flags import flags_without
from app.database import sessionmanager
from app.utils import get_settings
from sqlalchemy import update
from app.models import User
import asyncio
import sys


async def fix_year_summary_flag(year: int):
    settings = get_settings()
    flag = f"year-summary-{year}"

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        result = await session.execute(
            update(User)
            .filter(User.flags.contains([flag]))
            .values(flags=flags_without(flag))
            .execution_options(synchronize_session=False)
        )

        await session.commit()

    await sessionmanager.close()

    print(f"Removed {flag} flag from {result.rowcount} users")


if __name__ == "__main__":
    asyncio.run(fix_year_summary_flag(int(sys.argv[1])))
