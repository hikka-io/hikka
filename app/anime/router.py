from app.common.schemas.character import ContentCharacterPaginationResponse
from app.common.schemas.anime import AnimePaginationResponse
from sqlalchemy.ext.asyncio import AsyncSession
from .utils import build_anime_filters
from fastapi import APIRouter, Depends
from app.database import get_session
from app.models import Anime, User
from app import meilisearch
from app import constants
from . import service

from app.dependencies import (
    auth_required,
    get_page,
    get_size,
)

from .dependencies import (
    validate_search_anime,
    validate_franchise,
    get_anime_info,
)

from .schemas import (
    AnimeStaffPaginationResponse,
    AnimeEpisodesListResponse,
    AnimeInfoResponse,
    AnimeSearchArgs,
)

from app.utils import (
    paginated_response,
    sort_by_ids,
    pagination,
)


router = APIRouter(prefix="/anime", tags=["Anime"])


@router.post(
    "",
    response_model=AnimePaginationResponse,
    summary="Anime catalog",
)
async def search_anime(
    session: AsyncSession = Depends(get_session),
    request_user: User | None = Depends(
        auth_required(optional=True, scope=[constants.SCOPE_READ_WATCHLIST])
    ),
    search: AnimeSearchArgs = Depends(validate_search_anime),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)

    filter_ids = []

    if search.query:
        exclude_content_ids = await service.anime_exclude_content_ids(
            session, search, request_user
        )

        meilisearch_result = await meilisearch.search(
            constants.SEARCH_INDEX_ANIME,
            filter=build_anime_filters(search, exclude_content_ids),
            query=search.query,
            sort=search.sort,
            page=page,
            size=size,
        )

        filter_ids = [hit["id"] for hit in meilisearch_result["list"]]

        if not filter_ids:
            return paginated_response([], 0, page, limit)

        total = meilisearch_result["pagination"]["total"]
        offset = 0

    else:
        total = await service.anime_search_total(
            session, search, filter_ids, request_user
        )

    if total == 0:
        return paginated_response([], 0, page, limit)

    anime = await service.anime_search(
        session, search, filter_ids, request_user, limit, offset
    )

    anime = anime.unique().all()

    # Database sorts page by catalog sort and we need relevance
    # order Meilisearch returned search results in
    if filter_ids:
        anime = sort_by_ids(anime, filter_ids)

    return paginated_response(anime, total, page, limit)


@router.get(
    "/{slug}",
    response_model=AnimeInfoResponse,
    summary="Anime info",
)
async def anime_slug(anime: Anime = Depends(get_anime_info)):
    return anime


@router.get(
    "/{slug}/characters",
    response_model=ContentCharacterPaginationResponse,
    summary="Anime characters",
)
async def anime_characters(
    session: AsyncSession = Depends(get_session),
    anime: Anime = Depends(get_anime_info),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.anime_characters_count(session, anime)
    characters = await service.anime_characters(session, anime, limit, offset)

    return paginated_response(characters.all(), total, page, limit)


@router.get(
    "/{slug}/staff",
    response_model=AnimeStaffPaginationResponse,
    summary="Anime staff",
)
async def anime_staff(
    session: AsyncSession = Depends(get_session),
    anime: Anime = Depends(get_anime_info),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.anime_staff_count(session, anime)
    staff = await service.anime_staff(session, anime, limit, offset)

    return paginated_response(staff.unique().all(), total, page, limit)


@router.get(
    "/{slug}/episodes",
    response_model=AnimeEpisodesListResponse,
    summary="Anime episodes",
)
async def anime_episodes(
    session: AsyncSession = Depends(get_session),
    anime: Anime = Depends(get_anime_info),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.anime_episodes_count(session, anime)
    episodes = await service.anime_episodes(session, anime, limit, offset)

    return paginated_response(episodes.all(), total, page, limit)


@router.get(
    "/{slug}/recommendations",
    response_model=AnimePaginationResponse,
    summary="Anime recommendations",
)
async def anime_recommendations(
    session: AsyncSession = Depends(get_session),
    request_user: User | None = Depends(
        auth_required(optional=True, scope=[constants.SCOPE_READ_WATCHLIST])
    ),
    anime: Anime = Depends(get_anime_info),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.anime_recommendations_count(session, anime)
    recommendations = await service.anime_recommendations(
        session, anime, request_user, limit, offset
    )

    return paginated_response(
        recommendations.unique().all(), total, page, limit
    )


# TODO: remove me!
@router.get(
    "/{slug}/franchise",
    response_model=AnimePaginationResponse,
    summary="Franchise entries",
)
async def anime_franchise(
    session: AsyncSession = Depends(get_session),
    request_user: User | None = Depends(
        auth_required(optional=True, scope=[constants.SCOPE_READ_WATCHLIST])
    ),
    anime: Anime = Depends(validate_franchise),
    page: int = Depends(get_page),
    size: int = Depends(get_size),
):
    limit, offset = pagination(page, size)
    total = await service.franchise_count(session, anime)
    franchise = await service.franchise(
        session, anime, request_user, limit, offset
    )

    return paginated_response(franchise.unique().all(), total, page, limit)
