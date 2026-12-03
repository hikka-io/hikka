from sqlalchemy.ext.asyncio import AsyncSession
from app.service import get_system_timestamp
from app.utils import to_timestamp, utcnow
from sqlalchemy.orm import selectinload, noload
from app.database import sessionmanager
from .pipeline import queue_update
from sqlalchemy import select, asc
from datetime import datetime
from app import constants
from uuid import UUID

from app.models import (
    UserExport,
    AnimeWatch,
    MangaRead,
    NovelRead,
    Anime,
    Manga,
    Novel,
    User,
    Log,
)


async def get_export_data(session: AsyncSession, user_id: UUID):
    watch_list = await session.scalars(
        select(AnimeWatch)
        .filter(AnimeWatch.user_id == user_id)
        .options(
            selectinload(AnimeWatch.anime)
            .load_only(Anime.mal_id, Anime.slug)
            # Anime eager loads them by default, but export doesn't need it
            .options(noload(Anime.genres), noload(Anime.studios))
        )
        .order_by(AnimeWatch.updated.desc(), AnimeWatch.created.desc())
    )

    manga_read_list = await session.scalars(
        select(MangaRead)
        .filter(MangaRead.user_id == user_id)
        .options(
            selectinload(MangaRead.content)
            .load_only(Manga.mal_id, Manga.slug)
            # Manga eager loads them by default, but export doesn't need it
            .options(noload(Manga.genres), noload(Manga.magazines))
        )
        .order_by(MangaRead.updated.desc(), MangaRead.created.desc())
    )

    novel_read_list = await session.scalars(
        select(NovelRead)
        .filter(NovelRead.user_id == user_id)
        .options(
            selectinload(NovelRead.content)
            .load_only(Novel.mal_id, Novel.slug)
            # Novel eager loads them by default, but export doesn't need it
            .options(noload(Novel.genres), noload(Novel.magazines))
        )
        .order_by(NovelRead.updated.desc(), NovelRead.created.desc())
    )

    return {
        "anime": [
            {
                "mal_id": watch.anime.mal_id,
                "hikka_slug": watch.anime.slug,
                "created": to_timestamp(watch.created),
                "updated": to_timestamp(watch.updated),
                "rewatches": watch.rewatches,
                "episodes": watch.episodes,
                "status": watch.status,
                "score": watch.score,
                "note": watch.note,
            }
            for watch in watch_list
        ],
        "manga": [
            {
                "mal_id": read.content.mal_id,
                "hikka_slug": read.content.slug,
                "created": to_timestamp(read.created),
                "updated": to_timestamp(read.updated),
                "chapters": read.chapters,
                "volumes": read.volumes,
                "rereads": read.rereads,
                "status": read.status,
                "score": read.score,
                "note": read.note,
            }
            for read in manga_read_list
        ],
        "novel": [
            {
                "mal_id": read.content.mal_id,
                "hikka_slug": read.content.slug,
                "created": to_timestamp(read.created),
                "updated": to_timestamp(read.updated),
                "chapters": read.chapters,
                "volumes": read.volumes,
                "rereads": read.rereads,
                "status": read.status,
                "score": read.score,
                "note": read.note,
            }
            for read in novel_read_list
        ],
    }


async def queue_export(session: AsyncSession, log: Log):
    if log.user_id:
        await queue_update(session, constants.SYNC_UPDATE_EXPORT, log.user_id)


async def rebuild_export(session: AsyncSession, user_id: UUID):
    if not (
        user := await session.scalar(select(User).filter(User.id == user_id))
    ):
        return

    exported_list = await get_export_data(session, user.id)

    now = utcnow()

    if not (
        export := await session.scalar(
            select(UserExport).filter(UserExport.user == user)
        )
    ):
        export = UserExport(
            **{
                "created": now,
                "updated": now,
                "user": user,
            }
        )

    export.anime = exported_list["anime"]
    export.manga = exported_list["manga"]
    export.novel = exported_list["novel"]
    export.updated = now

    session.add(export)


async def generate_export(session: AsyncSession):
    # Get system timestamp for latest export update
    system_timestamp = await get_system_timestamp(
        session, "export", datetime(2025, 2, 25)
    )

    # Get new logs that were created since last update
    logs = await session.scalars(
        select(Log)
        .filter(
            Log.log_type.in_(
                [
                    constants.LOG_WATCH_CREATE,
                    constants.LOG_WATCH_UPDATE,
                    constants.LOG_WATCH_DELETE,
                    constants.LOG_READ_CREATE,
                    constants.LOG_READ_UPDATE,
                    constants.LOG_READ_DELETE,
                    # Bulk list changes from settings
                    constants.LOG_SETTINGS_IMPORT_WATCH,
                    constants.LOG_SETTINGS_IMPORT_READ,
                    constants.LOG_SETTINGS_WATCH_DELETE,
                    constants.LOG_SETTINGS_READ_DELETE,
                ]
            )
        )
        .filter(Log.created > system_timestamp.timestamp)
        .order_by(asc(Log.created))
    )

    user_ids = []

    for log in logs:
        # We set timestamp here because after thay it won't be set due to continue
        system_timestamp.timestamp = log.created

        # Here we add user ids to list which will be porcessed further on
        if log.user_id and log.user_id not in user_ids:
            user_ids.append(log.user_id)

    for user_id in user_ids:
        await rebuild_export(session, user_id)

    await session.commit()


async def update_export():
    """Generate users export from logs"""

    async with sessionmanager.session() as session:
        await generate_export(session)
