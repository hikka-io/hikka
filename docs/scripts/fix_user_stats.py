from app.sync.digests.user_stats import rebuild_user_stats
from app.database import sessionmanager
from app.utils import get_settings
from sqlalchemy import select
from app.models import User
import asyncio


async def fix_user_stats():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        user_ids = (await session.scalars(select(User.id))).all()

        for index, user_id in enumerate(user_ids, start=1):
            await rebuild_user_stats(session, user_id)

            if index % 100 == 0:
                await session.commit()
                print(f"Rebuilt user stats for {index} users")

        await session.commit()

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(fix_user_stats())
