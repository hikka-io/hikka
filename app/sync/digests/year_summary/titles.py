from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Anime, Manga, Novel
from .constants import CONTENT_TYPES
from app.utils import chunkify
from sqlalchemy import select

content_models = {"anime": Anime, "manga": Manga, "novel": Novel}

# Keeps id lists under asyncpg parameter limit
ids_chunk_size = 5000


def title_info(content_type, content):
    original_key = "title_ja" if content_type == "anime" else "title_original"

    return {
        "id": content.id,
        "content_type": content_type,
        "slug": content.slug,
        "title_ua": content.title_ua,
        "title_en": content.title_en,
        original_key: getattr(content, original_key),
        "image": content.image,
        "duration": content.duration if content_type == "anime" else None,
        "score": content.score,
        "scored_by": content.scored_by,
    }


# Compact title reference stored in digest
def title_ref(title):
    return {
        key: value
        for key, value in title.items()
        if key not in ["id", "duration", "score", "scored_by"]
    }


# Every title from history, by content type and string id
async def fetch_titles(session: AsyncSession, history):
    ids = {content_type: set() for content_type in content_models}

    for entry in history:
        content_type = CONTENT_TYPES.get(entry.history_type)

        if content_type:
            ids[content_type].add(entry.target_id)

    titles = {content_type: {} for content_type in content_models}

    for content_type, model in content_models.items():
        for ids_chunk in chunkify(list(ids[content_type]), ids_chunk_size):
            result = await session.scalars(
                select(model).filter(model.id.in_(ids_chunk))
            )

            for content in result:
                titles[content_type][str(content.id)] = title_info(
                    content_type, content
                )

    return titles
