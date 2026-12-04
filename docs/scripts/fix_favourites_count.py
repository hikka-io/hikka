from app.service import content_type_to_content_class
from sqlalchemy import select, update, exists, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import sessionmanager
from app.utils import get_settings
from app.models import Favourite
from app import constants
import asyncio


async def recalculate_favourites_count(session: AsyncSession):
    for content_type in [
        constants.CONTENT_COLLECTION,
        constants.CONTENT_CHARACTER,
        constants.CONTENT_PERSON,
        constants.CONTENT_ANIME,
        constants.CONTENT_MANGA,
        constants.CONTENT_NOVEL,
    ]:
        content_model = content_type_to_content_class[content_type]

        counts = (
            select(
                Favourite.content_id,
                func.count(Favourite.id).label("favourites_count"),
            )
            .filter(
                Favourite.content_type == content_type,
                Favourite.deleted == False,  # noqa: E712
            )
            .group_by(Favourite.content_id)
            .subquery()
        )

        await session.execute(
            update(content_model)
            .filter(
                content_model.id == counts.c.content_id,
                content_model.favourites_count != counts.c.favourites_count,
            )
            .values(favourites_count=counts.c.favourites_count)
            .execution_options(synchronize_session=False)
        )

        # Titles nobody favourites anymore go back to zero
        await session.execute(
            update(content_model)
            .filter(
                content_model.favourites_count != 0,
                ~exists().where(
                    Favourite.content_type == content_type,
                    Favourite.content_id == content_model.id,
                    Favourite.deleted == False,  # noqa: E712
                ),
            )
            .values(favourites_count=0)
            .execution_options(synchronize_session=False)
        )

        await session.commit()

        print(f"Recalculated favourites count for {content_type}")


async def fix_favourites_count():
    settings = get_settings()

    sessionmanager.init(settings.database.endpoint)

    async with sessionmanager.session() as session:
        await recalculate_favourites_count(session)

    await sessionmanager.close()


if __name__ == "__main__":
    asyncio.run(fix_favourites_count())
