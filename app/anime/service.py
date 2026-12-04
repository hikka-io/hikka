from sqlalchemy import select, desc, exists, ScalarResult, Select
from app.common.service.sort import build_anime_order_by
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import with_loader_criteria
from app.service import anime_search_filter
from sqlalchemy.orm import selectinload
from sqlalchemy.orm import joinedload
from .schemas import AnimeSearchArgs
from sqlalchemy import func

from app.models import (
    AnimeRecommendation,
    AnimeCharacter,
    CompanyAnime,
    AnimeEpisode,
    AnimeStaff,
    AnimeWatch,
    Character,
    Company,
    Person,
    Anime,
    User,
)


async def get_anime_info_by_slug(
    session: AsyncSession, slug: str
) -> Anime | None:
    return await session.scalar(
        select(Anime)
        .filter(
            Anime.slug == slug.lower(),  # type: ignore
            Anime.deleted == False,  # noqa: E712
        )
        .options(
            selectinload(Anime.companies).selectinload(CompanyAnime.company),
            selectinload(Anime.genres),
        )
    )


async def anime_characters(
    session: AsyncSession, anime: Anime, limit: int, offset: int
) -> ScalarResult[AnimeCharacter]:
    return await session.scalars(
        select(AnimeCharacter)
        .join(Character, AnimeCharacter.character)
        .filter(AnimeCharacter.anime == anime)
        .options(joinedload(AnimeCharacter.character))
        .order_by(
            desc(AnimeCharacter.main),
            desc(Character.favorites),
            desc(Character.content_id),
        )
        .limit(limit)
        .offset(offset)
    )


async def anime_staff(
    session: AsyncSession, anime: Anime, limit: int, offset: int
) -> ScalarResult[AnimeStaff]:
    return await session.scalars(
        select(AnimeStaff)
        .join(Person, AnimeStaff.person)
        .filter(AnimeStaff.anime == anime)
        .options(joinedload(AnimeStaff.person))
        .options(joinedload(AnimeStaff.roles))
        .order_by(
            AnimeStaff.weight.desc(),
            Person.name_en.asc(),
            AnimeStaff.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    )


async def anime_episodes_count(session: AsyncSession, anime: Anime) -> int:
    return await session.scalar(
        select(func.count(AnimeEpisode.id)).filter(AnimeEpisode.anime == anime)
    )


async def anime_episodes(
    session: AsyncSession, anime: Anime, limit: int, offset: int
) -> ScalarResult[AnimeEpisode]:
    return await session.scalars(
        select(AnimeEpisode)
        .filter(AnimeEpisode.anime == anime)
        .order_by(AnimeEpisode.index)
        .limit(limit)
        .offset(offset)
    )


async def anime_staff_count(session: AsyncSession, anime: Anime) -> int:
    return await session.scalar(
        select(func.count(AnimeStaff.id)).filter(AnimeStaff.anime == anime)
    )


async def franchise_count(session: AsyncSession, anime: Anime) -> int:
    return await session.scalar(
        select(func.count(Anime.id)).filter(
            Anime.franchise_id == anime.franchise_id,
            Anime.deleted == False,  # noqa: E712
        )
    )


async def franchise(
    session: AsyncSession,
    anime: Anime,
    request_user: User | None,
    limit: int,
    offset: int,
):
    # Load request user watch statuses here
    load_options = [
        joinedload(Anime.watch),
        with_loader_criteria(
            AnimeWatch,
            AnimeWatch.user_id == request_user.id if request_user else None,
        ),
    ]

    return await session.scalars(
        select(Anime)
        .filter(
            Anime.franchise_id == anime.franchise_id,
            Anime.deleted == False,  # noqa: E712
        )
        .order_by(Anime.start_date.desc(), Anime.id.desc())
        .options(*load_options)
        .limit(limit)
        .offset(offset)
    )


async def anime_recommendations(
    session: AsyncSession,
    anime: Anime,
    request_user: User | None,
    limit: int,
    offset: int,
) -> ScalarResult[Anime]:
    # Load request user watch statuses here
    load_options = [
        joinedload(Anime.watch),
        with_loader_criteria(
            AnimeWatch,
            AnimeWatch.user_id == request_user.id if request_user else None,
        ),
    ]

    return await session.scalars(
        select(Anime)
        .join(
            AnimeRecommendation,
            AnimeRecommendation.recommendation_id == Anime.id,
        )
        .filter(
            AnimeRecommendation.anime == anime,
            Anime.deleted == False,  # noqa: E712
        )
        .order_by(
            desc(AnimeRecommendation.weight),
            desc(Anime.content_id),
        )
        .options(*load_options)
        .limit(limit)
        .offset(offset)
    )


async def anime_recommendations_count(
    session: AsyncSession, anime: Anime
) -> int:
    return await session.scalar(
        select(func.count(AnimeRecommendation.id))
        .join(
            Anime,
            AnimeRecommendation.recommendation_id == Anime.id,
        )
        .filter(
            AnimeRecommendation.anime == anime,
            Anime.deleted == False,  # noqa: E712
        )
    )


async def anime_characters_count(session: AsyncSession, anime: Anime) -> int:
    return await session.scalar(
        select(func.count(AnimeCharacter.id)).filter(
            AnimeCharacter.anime == anime
        )
    )


async def company_count(session: AsyncSession, slugs: list[str]):
    return await session.scalar(
        select(func.count(Company.id)).filter(Company.slug.in_(slugs))
    )


def anime_exclude_watch_filter(
    search: AnimeSearchArgs, query: Select, request_user: User | None
):
    if not request_user or not search.exclude_watch_status:
        return query

    return query.filter(
        ~exists().where(
            AnimeWatch.deleted == False,  # noqa: E712
            AnimeWatch.status.in_(search.exclude_watch_status),
            AnimeWatch.user_id == request_user.id,
            AnimeWatch.anime_id == Anime.id,
        )
    )


async def anime_exclude_content_ids(
    session: AsyncSession, search: AnimeSearchArgs, request_user: User | None
) -> list[str]:
    if not request_user or not search.exclude_watch_status:
        return []

    content_ids = await session.scalars(
        select(Anime.content_id)
        .join(AnimeWatch, AnimeWatch.anime_id == Anime.id)
        .filter(
            AnimeWatch.user_id == request_user.id,
            AnimeWatch.status.in_(search.exclude_watch_status),
            AnimeWatch.deleted == False,  # noqa: E712
        )
    )

    return content_ids.all()


async def anime_search(
    session: AsyncSession,
    search: AnimeSearchArgs,
    filter_ids: list[str],
    request_user: User | None,
    limit: int,
    offset: int,
):
    # Load request user watch statuses here
    load_options = [
        joinedload(Anime.watch),
        with_loader_criteria(
            AnimeWatch,
            AnimeWatch.user_id == request_user.id if request_user else None,
        ),
    ]

    query = select(Anime).filter(Anime.deleted == False)  # noqa: E712

    if filter_ids:
        query = query.filter(Anime.content_id.in_(filter_ids))

    # NOTE: we should have dedicated nsfw filter
    # and don't do stupid things like this
    hide_nsfw = len(filter_ids) == 0

    query = anime_search_filter(search, query, hide_nsfw)
    query = anime_exclude_watch_filter(search, query, request_user)

    query = query.order_by(*build_anime_order_by(search.sort))

    query = query.options(*load_options)
    query = query.limit(limit).offset(offset)

    return await session.scalars(query)


async def anime_search_total(
    session: AsyncSession,
    search: AnimeSearchArgs,
    filter_ids: list[str],
    request_user: User | None,
):
    query = select(func.count(Anime.id)).filter(Anime.deleted == False)  # noqa: E712

    if filter_ids:
        query = query.filter(Anime.content_id.in_(filter_ids))

    # NOTE: we should have dedicated nsfw filter
    # and don't do stupid things like this
    hide_nsfw = len(filter_ids) == 0

    query = anime_search_filter(search, query, hide_nsfw)
    query = anime_exclude_watch_filter(search, query, request_user)

    return await session.scalar(query)
