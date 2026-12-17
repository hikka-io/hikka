from app.models import Anime, Manga, Novel, Company, CompanyAnime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, lazyload
from . import constants as summary_constants
from app.utils import chunkify
from sqlalchemy import select
from app import constants


content_models = {"anime": Anime, "manga": Manga, "novel": Novel}

# Keeps id lists under asyncpg parameter limit
ids_chunk_size = 5000

ref_keys = [
    "content_type",
    "slug",
    "title_ua",
    "title_en",
    "title_ja",
    "title_original",
    "image",
    "year",
]


def title_info(content_type, content):
    original_key = "title_ja" if content_type == "anime" else "title_original"
    anime = content_type == "anime"

    return {
        "id": content.id,
        "content_type": content_type,
        "slug": content.slug,
        "title_ua": content.title_ua,
        "title_en": content.title_en,
        original_key: getattr(content, original_key),
        "image": content.image,
        "media_type": content.media_type,
        "year": content.year,
        "start_date": content.start_date,
        "franchise_id": content.franchise_id,
        "duration": content.duration if anime else None,
        "source": content.source if anime else None,
        "score": content.score,
        "scored_by": content.scored_by,
        "native_score": content.native_score,
        "native_scored_by": content.native_scored_by,
    }


# Compact title reference stored in digest
def title_ref(title):
    return {key: title[key] for key in ref_keys if key in title}


# Same key lists and list counts use
def title_key(title):
    return (title["content_type"], str(title["id"]))


def native_score_used(title):
    return (
        title["native_scored_by"] or 0
    ) >= summary_constants.NATIVE_SCORE_MIN_VOTES


def community_score(title):
    if native_score_used(title):
        return title["native_score"]

    return title["score"] or None


# Page shows Hikka label only next to native score
def community_fields(title):
    community = community_score(title)

    return {
        "community": round(community, 2) if community else None,
        "native": bool(community) and native_score_used(title),
    }


# Openings with Spotify link go first
def find_opening(ost):
    openings = sorted(
        [
            entry
            for entry in ost or []
            if entry.get("ost_type") == constants.OST_OPENING
        ],
        key=lambda entry: (not entry.get("spotify"), entry.get("index") or 0),
    )

    if not openings:
        return None

    return {
        "title": openings[0].get("title"),
        "author": openings[0].get("author"),
        "spotify": openings[0].get("spotify"),
    }


async def fetch_studios(session: AsyncSession, anime_ids):
    studios = {}

    for ids_chunk in chunkify(anime_ids, ids_chunk_size):
        result = await session.execute(
            select(CompanyAnime.anime_id, Company.slug, Company.name)
            .join(Company, Company.id == CompanyAnime.company_id)
            .filter(
                CompanyAnime.type == constants.COMPANY_ANIME_STUDIO,
                CompanyAnime.anime_id.in_(ids_chunk),
            )
            .order_by(Company.slug.asc())
        )

        for entry in result:
            studios.setdefault(str(entry.anime_id), []).append(
                {"slug": entry.slug, "name": entry.name}
            )

    return studios


# Every title from history, by content type and string id
async def fetch_titles(session: AsyncSession, history):
    ids = {content_type: set() for content_type in content_models}

    for entry in history:
        content_type = summary_constants.CONTENT_TYPES.get(entry.history_type)

        if content_type:
            ids[content_type].add(entry.target_id)

    titles = {content_type: {} for content_type in content_models}

    for content_type, model in content_models.items():
        for ids_chunk in chunkify(list(ids[content_type]), ids_chunk_size):
            result = await session.scalars(
                select(model)
                .filter(model.id.in_(ids_chunk))
                .options(lazyload("*"), joinedload(model.image_relation))
            )

            for content in result:
                title = title_info(content_type, content)

                if content_type == "anime":
                    title["opening"] = find_opening(content.ost)

                titles[content_type][str(content.id)] = title

    studios = await fetch_studios(session, list(ids["anime"]))

    for content_ref, title in titles["anime"].items():
        title["studios"] = studios.get(content_ref, [])

    return titles
