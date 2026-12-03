from app.sync.digests.activity import rebuild_activity
from app.utils import get_settings, utcnow
from app.database import sessionmanager
from sqlalchemy import select, distinct
from datetime import timedelta
from app.models import Log
import asyncio


async def fix_activity_digest():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        user_ids = await session.scalars(
            select(distinct(Log.user_id)).filter(
                Log.created >= utcnow() - timedelta(days=365),
                Log.user_id != None,  # noqa: E711
            )
        )

        for index, user_id in enumerate(user_ids.all(), start=1):
            await rebuild_activity(session, user_id)

            if index % 100 == 0:
                await session.commit()
                print(f"Rebuilt activity for {index} users")

        await session.commit()

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(fix_activity_digest())
