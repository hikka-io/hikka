from app.models.association import genres_anime_association_table
from app.models.association import genres_manga_association_table
from app.models.association import genres_novel_association_table
from sqlalchemy.ext.asyncio import AsyncSession
from . import constants as summary_constants
from app.models import History, Genre
from collections import Counter
from datetime import datetime
from sqlalchemy import select
from app import constants


async def fetch_genres(session: AsyncSession):
    genres = await session.scalars(select(Genre))

    return {
        genre.id: {
            "name_ua": genre.name_ua,
            "name_en": genre.name_en,
            "slug": genre.slug,
        }
        for genre in genres
    }


# Genres of every title in period history, grouped by content type
async def fetch_title_genres(
    session: AsyncSession, start: datetime, end: datetime
):
    title_genres = {"anime": {}, "manga": {}, "novel": {}}

    for content_type, history_type, content_id, genre_id in [
        (
            "anime",
            constants.HISTORY_WATCH,
            genres_anime_association_table.c.anime_id,
            genres_anime_association_table.c.genre_id,
        ),
        (
            "manga",
            constants.HISTORY_READ_MANGA,
            genres_manga_association_table.c.manga_id,
            genres_manga_association_table.c.genre_id,
        ),
        (
            "novel",
            constants.HISTORY_READ_NOVEL,
            genres_novel_association_table.c.novel_id,
            genres_novel_association_table.c.genre_id,
        ),
    ]:
        result = await session.execute(
            select(
                content_id.label("content_id"),
                genre_id.label("genre_id"),
            ).filter(
                content_id.in_(
                    select(History.target_id).filter(
                        History.history_type == history_type,
                        History.created >= start,
                        History.created < end,
                    )
                )
            )
        )

        for entry in result:
            title_genres[content_type].setdefault(entry.content_id, []).append(
                entry.genre_id
            )

    return title_genres


def find_top_genres(genres, title_genres, user_status):
    top_genres = {"anime": [], "manga": [], "novel": []}

    for content_type in user_status:
        content_ids = set(
            user_status[content_type][summary_constants.PLANNED]
            + user_status[content_type][summary_constants.COMPLETED]
        )

        counter = Counter()
        for content_id in content_ids:
            counter.update(title_genres[content_type].get(content_id, []))

        # Equal counts are ordered by slug to keep result stable
        ranking = sorted(
            counter.items(),
            key=lambda entry: (-entry[1], genres[entry[0]]["slug"]),
        )

        for genre_id, count in ranking[: summary_constants.TOP_GENRES_LIMIT]:
            if count < summary_constants.MIN_GENRE_OCCURENCES:
                continue

            top_genres[content_type].append(genres[genre_id] | {"count": count})

    return top_genres
