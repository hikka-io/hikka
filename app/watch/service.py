from app.common.service.duration import recalculate_watch_duration
from app.common.service.duration import recalculate_watch_stats
from app.common.service.sort import build_anime_order_by
from sqlalchemy import select, desc, func, ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager
from sqlalchemy.orm import joinedload
from app.utils import utcnow
from app import constants
import random

from app.models import (
    AnimeWatch,
    Follow,
    Anime,
    User,
)

from .schemas import (
    AnimeWatchSearchArgs,
    WatchArgs,
)

from app.service import (
    get_or_create_anime_watch,
    anime_search_filter,
    anime_loadonly,
    create_log,
)


async def get_user_watch_stats(session: AsyncSession, user: User, status: str):
    return await session.scalar(
        select(func.count(AnimeWatch.id))
        .join(Anime)
        .filter(
            Anime.deleted == False,  # noqa: E712
            AnimeWatch.status == status,
            AnimeWatch.user == user,
        )
    )


async def generate_watch_stats(
    session: AsyncSession, user: User, watch: AnimeWatch | None = None
) -> User:
    await recalculate_watch_duration(
        session,
        AnimeWatch.id == watch.id if watch else AnimeWatch.user_id == user.id,
    )

    await recalculate_watch_stats(session, User.id == user.id)

    await session.refresh(user, ["anime_stats"])

    if watch is not None:
        await session.refresh(watch, ["duration"])

    return user


async def save_watch(
    session: AsyncSession, anime: Anime, user: User, args: WatchArgs
):
    now = utcnow()
    log_type = constants.LOG_WATCH_UPDATE

    # Create watch record if missing
    watch, created = await get_or_create_anime_watch(
        session, anime, user, args.status, now
    )

    if created:
        log_type = constants.LOG_WATCH_CREATE

        # Generally I think it's bad idea to modify user passed args
        # but this would allow us to keep existing logic so why not
        # We only default start date if user didn't pass one
        # and it won't end up after the end date user passed
        if args.start_date is None and (
            args.end_date is None or args.end_date >= now
        ):
            args.start_date = now

    # Same as with start_date we modify user passed args
    # in special case to simplify our lives
    if (
        args.status == constants.WATCH_COMPLETED
        and args.end_date is None
        and watch.end_date is None
    ):
        args.end_date = now

    log_before = {}
    log_after = {}

    # Set attributes from args to watch record
    for key, new_value in args.model_dump().items():
        # Here we add changes to log's before/after dicts only if there are changes
        # New record had nothing before so its log lists every passed value
        old_value = None if created else getattr(watch, key)

        if old_value != new_value:
            log_before[key] = old_value
            setattr(watch, key, new_value)
            log_after[key] = new_value

    # Calculate duration and update updated field
    watch.updated = now

    # Update user last list update
    user.updated = now

    changed = log_before != {} and log_after != {} and log_before != log_after

    if changed:
        await create_log(
            session,
            log_type,
            user,
            anime.id,
            {
                "before": log_before,
                "after": log_after,
            },
        )

    await session.commit()

    if changed:
        await generate_watch_stats(session, user, watch)

    return watch


async def delete_watch(session: AsyncSession, watch: AnimeWatch, user: User):
    await session.delete(watch)

    # Update user last list update
    user.updated = utcnow()

    await create_log(
        session,
        constants.LOG_WATCH_DELETE,
        user,
        watch.anime.id,
    )

    await session.commit()

    await generate_watch_stats(session, user)


async def random_watch(session: AsyncSession, user: User, status: str | None):
    anime_ids = await session.scalars(
        select(AnimeWatch.anime_id)
        .join(Anime)
        .filter(
            Anime.deleted == False,  # noqa: E712
            AnimeWatch.status == status,
            AnimeWatch.user == user,
        )
    )

    anime = await session.scalar(
        select(Anime).filter(Anime.id == random.choice(anime_ids.all()))
    )

    return anime


async def get_user_watch_list(
    session: AsyncSession,
    search: AnimeWatchSearchArgs,
    user: User,
    limit: int,
    offset: int,
) -> ScalarResult[AnimeWatch]:
    query = select(AnimeWatch).filter(
        Anime.deleted == False,  # noqa: E712
        AnimeWatch.user == user,
    )

    if search.watch_status:
        query = query.filter(AnimeWatch.status == search.watch_status)

    return await session.scalars(
        anime_search_filter(search, query.join(Anime), False)
        .order_by(*build_anime_order_by(search.sort))
        .options(anime_loadonly(joinedload(AnimeWatch.anime)))
        .limit(limit)
        .offset(offset)
    )


async def get_user_watch_list_count(
    session: AsyncSession, search: AnimeWatchSearchArgs, user: User
) -> int:
    query = select(func.count(AnimeWatch.id)).filter(
        Anime.deleted == False,  # noqa: E712
        AnimeWatch.user == user,
    )

    if search.watch_status:
        query = query.filter(AnimeWatch.status == search.watch_status)

    query = anime_search_filter(search, query.join(Anime), False)

    return await session.scalar(query)


async def get_anime_watch_following_total(
    session: AsyncSession, user: User, anime: Anime
):
    return await session.scalar(
        select(func.count(User.id))
        .join(Follow, Follow.followed_user_id == User.id)
        .filter(Follow.user_id == user.id)
        .join(User.watch)
        .filter(AnimeWatch.anime == anime)
    )


async def get_anime_watch_following(
    session: AsyncSession, user: User, anime: Anime, limit: int, offset: int
):
    return await session.scalars(
        select(User)
        .join(Follow, Follow.followed_user_id == User.id)
        .filter(Follow.user_id == user.id)
        .join(User.watch)
        .filter(AnimeWatch.anime == anime)
        .options(contains_eager(User.watch))
        .order_by(desc(AnimeWatch.score), desc(AnimeWatch.updated))
        .limit(limit)
        .offset(offset)
    )
