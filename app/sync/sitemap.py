from app.models import Anime, Manga, Novel
from app.database import sessionmanager
from app.utils import get_settings
from app.utils import to_timestamp
from sqlalchemy import desc, func
from sqlalchemy import select
from app import constants
import json
import math


async def generate_sitemap(session, content_type):
    model = {
        constants.CONTENT_ANIME: Anime,
        constants.CONTENT_MANGA: Manga,
        constants.CONTENT_NOVEL: Novel,
    }.get(content_type)

    result = []

    limit = 10000
    total = await session.scalar(
        select(func.count(model.id)).filter(
            model.deleted == False,  # noqa: E712
        )
    )
    pages = math.ceil(total / limit) + 1

    for page in range(1, pages):
        offset = (limit * (page)) - limit

        data = await session.execute(
            select(model.slug, model.updated)
            .filter(model.deleted == False)  # noqa: E712
            .order_by(
                desc(model.score),
                desc(model.scored_by),
                desc(model.id),
            )
            .limit(limit)
            .offset(offset)
        )

        for entry in data:
            result.append(
                {
                    "updated_at": to_timestamp(entry[1]),
                    "slug": entry[0],
                }
            )

    return result


async def update_sitemap():
    """Generate sitemap files"""

    settings = get_settings()

    async with sessionmanager.session() as session:
        for content_type in [
            constants.CONTENT_ANIME,
            constants.CONTENT_MANGA,
            constants.CONTENT_NOVEL,
        ]:
            # Opening file for writing empties it so data comes first
            result = await generate_sitemap(session, content_type)
            path = (
                f"{settings.backend.sitemap_path}/sitemap_{content_type}.json"
            )

            with open(path, "w") as file:
                file.write(json.dumps(result))
