from app.models import AnimeWatch, Anime, Manga, Novel, Read
from sqlalchemy.ext.asyncio import AsyncSession
from collections import Counter
from .constants import PLANNED
from sqlalchemy import select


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


def list_entry(user_list, title):
    return user_list.get((title["content_type"], str(title["id"])))


# Score from list, replayed score if title is no longer there
def list_score(user_list, state):
    entry = list_entry(user_list, state["title"])
    return entry["score"] if entry else state["score"] or 0


def list_status(user_list, state):
    entry = list_entry(user_list, state["title"])
    return entry["status"] if entry else state["status"]


def count_planned(user_list):
    planned = Counter(
        content_type
        for (content_type, _), entry in user_list.items()
        if entry["status"] == PLANNED
    )

    return dict(planned)
