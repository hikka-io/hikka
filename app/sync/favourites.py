from app.service import content_type_to_content_class
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from app.models import Favourite, Log


async def update_favourites_count(session: AsyncSession, log: Log):
    content_type = log.data["content_type"]
    content_model = content_type_to_content_class[content_type]

    # Recount instead of adding one so retries and replays stay correct
    favourites_count = (
        select(func.count(Favourite.id))
        .filter(
            Favourite.content_type == content_type,
            Favourite.content_id == log.target_id,
            Favourite.deleted == False,  # noqa: E712
        )
        .scalar_subquery()
    )

    await session.execute(
        update(content_model)
        .filter(content_model.id == log.target_id)
        .values(favourites_count=favourites_count)
        .execution_options(synchronize_session=False)
    )
