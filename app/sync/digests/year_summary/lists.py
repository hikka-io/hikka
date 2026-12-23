from app.models import AnimeWatch, Anime, Manga, Novel, Read
from sqlalchemy.ext.asyncio import AsyncSession
from . import constants as summary_constants
from sqlalchemy import select, func, union
from collections import Counter
from .titles import title_key


def list_queries(user_ids):
    queries = {
        "anime": select(
            AnimeWatch.user_id,
            AnimeWatch.anime_id.label("content_id"),
            AnimeWatch.status,
            AnimeWatch.score,
            Anime.franchise_id,
        )
        .join(Anime, Anime.id == AnimeWatch.anime_id)
        .filter(
            AnimeWatch.user_id.in_(user_ids),
            AnimeWatch.deleted == False,  # noqa: E712
            Anime.deleted == False,  # noqa: E712
        )
    }

    for content_type, model in [("manga", Manga), ("novel", Novel)]:
        queries[content_type] = (
            select(
                Read.user_id,
                Read.content_id,
                Read.status,
                Read.score,
                model.franchise_id,
            )
            .join(model, model.id == Read.content_id)
            .filter(
                Read.user_id.in_(user_ids),
                Read.content_type == content_type,
                Read.deleted == False,  # noqa: E712
                model.deleted == False,  # noqa: E712
            )
        )

    return queries


# Lists as they are at run time, digest is their year end snapshot
async def fetch_lists(session: AsyncSession, user_ids):
    lists = {}

    for content_type, query in list_queries(user_ids).items():
        for entry in await session.execute(query):
            user_list = lists.setdefault(str(entry.user_id), {})
            user_list[(content_type, str(entry.content_id))] = {
                "status": entry.status,
                "score": entry.score,
                "franchise_id": entry.franchise_id,
            }

    return lists


# History alone can't tell that title was removed from list
def drop_unlisted(users, lists):
    for user_ref, user in users.items():
        user_list = lists.get(user_ref, {})

        user["titles"] = {
            key: state
            for key, state in user["titles"].items()
            if key in user_list
        }


def list_entry(user_list, title):
    return user_list.get(title_key(title))


# Lists holding each title, over every user
async def fetch_list_counts(session: AsyncSession):
    list_counts = {}

    result = await session.execute(
        select(AnimeWatch.anime_id, func.count(AnimeWatch.id).label("count"))
        .filter(AnimeWatch.deleted == False)  # noqa: E712
        .group_by(AnimeWatch.anime_id)
    )

    for entry in result:
        list_counts[("anime", str(entry.anime_id))] = entry.count

    result = await session.execute(
        select(
            Read.content_type,
            Read.content_id,
            func.count(Read.id).label("count"),
        )
        .filter(Read.deleted == False)  # noqa: E712
        .group_by(Read.content_type, Read.content_id)
    )

    for entry in result:
        list_counts[(entry.content_type, str(entry.content_id))] = entry.count

    return list_counts


# Users with at least one title in any list
async def count_list_users(session: AsyncSession):
    list_users = union(
        select(AnimeWatch.user_id).filter(
            AnimeWatch.deleted == False  # noqa: E712
        ),
        select(Read.user_id).filter(Read.deleted == False),  # noqa: E712
    ).subquery()

    return await session.scalar(select(func.count()).select_from(list_users))


def list_count(list_counts, title):
    return list_counts.get(title_key(title), 0)


def list_score(user_list, state):
    return list_entry(user_list, state["title"])["score"]


def list_status(user_list, state):
    return list_entry(user_list, state["title"])["status"]


def count_planned(user_list):
    planned = Counter(
        content_type
        for (content_type, _), entry in user_list.items()
        if entry["status"] == summary_constants.PLANNED
    )

    return dict(planned)
