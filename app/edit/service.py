from app.models.list.read import MangaRead, NovelRead
from app.common.service.sort import build_order_by
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import with_loader_criteria
from sqlalchemy.sql.selectable import Select
from app.utils import round_datetime, utcnow
from app.common.service import get_images
from sqlalchemy.orm import joinedload
from .utils import calculate_before
from .utils import check_after
from app.utils import utcnow
from app import constants
import copy

from sqlalchemy import (
    ScalarResult,
    inspect,
    select,
    union,
    desc,
    func,
    and_,
    asc,
    or_,
)

from app.service import (
    get_user_by_username,
    get_content_by_slug,
    create_log,
)

from app.models import (
    CharacterRelation,
    CharacterMedia,
    AnimeCharacter,
    MangaCharacter,
    NovelCharacter,
    UserEditStats,
    CharacterEdit,
    MangaAuthor,
    NovelAuthor,
    AnimeWatch,
    PersonEdit,
    AnimeStaff,
    AnimeEdit,
    MangaEdit,
    NovelEdit,
    Character,
    Company,
    Magazine,
    Person,
    Genre,
    Anime,
    Manga,
    Novel,
    Image,
    Edit,
    User,
    Log,
)

from .constants import (
    FIRST_CONTENT_APPEARANCE_TO_MODEL,
    CONTENT_TYPE_TO_EDIT_MODEL,
    CHARACTER_TITLE_JOIN_MODELS,
    CONTENT_TO_MODEL,
)

from .schemas import (
    EditContentToDoEnum,
    EditContentTypeEnum,
    CharacterTodoArgs,
    ContentToDoEnum,
    EditSearchArgs,
    PersonTodoArgs,
    AnimeTodoArgs,
    MangaTodoArgs,
    NovelTodoArgs,
    EditArgs,
)

from .utils import (
    attach_images_to_edit,
    remove_document_images,
    get_sheet_image_urls,
    get_media_values,
    get_content_keys,
    calculate_before,
    merge_sheets,
    attach_image,
    get_changes,
    is_attached,
)


# This would introduce some headache in the future
# But this is proble for future me
# TODO: system edits currently don't have preview
# since we don't show them
def generate_content_preview(content_type: str, content) -> dict:
    match content_type:
        case constants.CONTENT_ANIME:
            return {
                "title_ja": content.title_ja,
                "title_en": content.title_en,
                "title_ua": content.title_ua,
                "slug": content.slug,
            }

        case constants.CONTENT_MANGA | constants.CONTENT_NOVEL:
            return {
                "title_original": content.title_original,
                "title_en": content.title_en,
                "title_ua": content.title_ua,
                "slug": content.slug,
            }

        case constants.CONTENT_PERSON:
            return {
                "name_ja": content.name_native,
                "name_en": content.name_en,
                "name_ua": content.name_ua,
                "slug": content.slug,
            }

        case constants.CONTENT_CHARACTER:
            return {
                "name_ja": content.name_ja,
                "name_en": content.name_en,
                "name_ua": content.name_ua,
                "slug": content.slug,
            }

        case _:
            return {}


async def update_edit_stats(session: AsyncSession, edit: Edit):
    if not (
        stats := await session.scalar(
            select(UserEditStats).filter(UserEditStats.user == edit.author)
        )
    ):
        stats = UserEditStats(
            **{"user": edit.author, "accepted": 0, "closed": 0, "denied": 0}
        )

    edits_count = await session.scalar(
        select(func.count(Edit.id)).filter(
            Edit.author == edit.author, Edit.status == edit.status
        )
    )

    setattr(stats, edit.status, edits_count)
    session.add(stats)
    await session.commit()

    return stats


async def get_edit(session: AsyncSession, edit_id: int) -> Edit | None:
    """Return Edit by edit_id"""

    return await session.scalar(
        select(Edit)
        .filter(Edit.edit_id == edit_id)
        .options(
            joinedload(CharacterEdit.content),
            joinedload(PersonEdit.content),
            joinedload(AnimeEdit.content),
            joinedload(MangaEdit.content),
            joinedload(NovelEdit.content),
        )
    )


async def lock_pending_edit(session: AsyncSession, edit: Edit) -> bool:
    """Lock edit until transaction ends and check it's still pending"""

    # Parallel requests for same edit wait here until the first one commits
    # and we reload edit since that request may have changed it
    await session.refresh(
        edit,
        [column.key for column in inspect(edit).mapper.column_attrs],
        with_for_update=True,
    )

    return edit.status == constants.EDIT_PENDING


def build_edit_order_by(sort: list[str]):
    return build_order_by(
        sort,
        order_mapping={
            "edit_id": Edit.edit_id,
            "created": Edit.created,
        },
        tiebreaker=desc(Edit.edit_id),
    )


async def edits_search_filter(
    session: AsyncSession,
    args: EditSearchArgs,
    query: Select,
):
    if args.author:
        author = await get_user_by_username(session, args.author)
        query = query.filter(Edit.author == author)

    if len(args.authors) > 0:
        include_authors = []
        exclude_authors = []

        for username in args.authors:
            if username.startswith("-"):
                exclude_authors.append(username[1:].lower())
            else:
                include_authors.append(username.lower())

        # Edit has single author so any of included ones is enough
        if include_authors:
            query = query.filter(
                Edit.author.has(func.lower(User.username).in_(include_authors))
            )

        if exclude_authors:
            query = query.filter(
                ~Edit.author.has(func.lower(User.username).in_(exclude_authors))
            )

    if args.moderator:
        moderator = await get_user_by_username(session, args.moderator)
        query = query.filter(Edit.moderator == moderator)

    if args.content_type:
        query = query.filter(Edit.content_type == args.content_type)

    if args.slug:
        content = await get_content_by_slug(
            session, args.content_type, args.slug
        )

        query = query.filter(Edit.content_id == content.id)

    if args.status:
        query = query.filter(Edit.status == args.status)

    query = query.filter(
        Edit.system_edit == False,  # noqa: E712
        Edit.hidden == False,  # noqa: E712
    )

    return query


async def count_users(session: AsyncSession, usernames: list[str]) -> int:
    return await session.scalar(
        select(func.count(User.id)).filter(
            func.lower(User.username).in_(usernames)
        )
    )


async def count_edits(session: AsyncSession, args: EditSearchArgs) -> int:
    """Count edits"""

    query = await edits_search_filter(
        session, args, select(func.count(Edit.id))
    )

    return await session.scalar(query)


async def get_edits(
    session: AsyncSession,
    args: EditSearchArgs,
    limit: int,
    offset: int,
) -> ScalarResult[Edit]:
    """Return all edits"""

    query = await edits_search_filter(session, args, select(Edit))
    query = query.order_by(*build_edit_order_by(args.sort))
    query = query.limit(limit).offset(offset)

    return await session.scalars(query)


async def update_pending_edit(
    session: AsyncSession,
    edit: Edit,
    user: User,
    args: EditArgs,
) -> Edit:
    """Update pending edit"""

    old_edit = {
        "description": edit.description,
        "after": edit.after,
    }

    edit.description = args.description
    edit.updated = utcnow()

    if isinstance(edit.content, Character):
        await save_proposal(
            session, edit, edit.content, args.after, args.base
        )

    else:
        edit.before = calculate_before(edit.content, args.after)
        edit.after = args.after

    updated_edit = {
        "description": edit.description,
        "after": edit.after,
    }

    session.add(edit)

    await create_log(
        session,
        constants.LOG_EDIT_UPDATE,
        user,
        edit.id,
        {
            "updated_edit": updated_edit,
            "old_edit": old_edit,
        },
    )

    await session.commit()

    # If user marked edit as auto accept we should do that
    # unless someone else changed its status after update was saved
    if args.auto and await lock_pending_edit(session, edit):
        await accept_pending_edit(
            session, edit, user, constants.LOG_EDIT_UPDATE_ACCEPT_AUTO
        )

    return edit


async def close_pending_edit(
    session: AsyncSession,
    edit: Edit,
) -> Edit:
    """Close pending edit"""

    if isinstance(edit.content, Character):
        await freeze_character_edit(session, edit)
        await release_edit_images(session, edit)

    edit.status = constants.EDIT_CLOSED
    edit.updated = utcnow()

    session.add(edit)

    await create_log(
        session,
        constants.LOG_EDIT_CLOSE,
        edit.author,
        edit.id,
    )

    await session.commit()

    await update_edit_stats(session, edit)

    return edit


async def accept_pending_edit(
    session: AsyncSession,
    edit: Edit,
    moderator: User,
    log_type: str = constants.LOG_EDIT_ACCEPT,
) -> Edit:
    """Accept pending edit"""

    content = edit.content

    # Content may have caught up with edit since it was created
    # so we only apply and store fields which still differ
    edit.after = check_after(edit.after, content)

    # Fix for SQLAlchemy shenanigans
    if hasattr(content, "ignored_fields"):
        content.ignored_fields = copy.deepcopy(content.ignored_fields)

    # We recalculate before here because field may have changed
    # Just in case, let's hope it won't happen on production
    # TODO: find better way to handle this behaviour

    # UPD: 02/12/26
    # The before state is calculated on the frontend by comparing against the "live" character data.
    # It is frozen and stored for logs purposes only after a moderator accepts or rejects the edit proposal.
    if isinstance(content, Character):
        await accept_character_edit(session, edit)
    # Other content types still use the previous approach to calculating the before state.
    else:
        before = {}

        for key, value in edit.after.items():
            before[key] = getattr(content, key)
            setattr(content, key, value)

            if hasattr(content, "ignored_fields"):
                if key not in content.ignored_fields:
                    content.ignored_fields.append(key)

        edit.before = before

    # Make sure content is marked to be updated in Meilisearch
    if hasattr(content, "needs_search_update"):
        content.needs_search_update = True

    edit.status = constants.EDIT_ACCEPTED
    edit.moderator = moderator
    edit.updated = utcnow()

    edit.content_preview = generate_content_preview(
        edit.content_type,
        content,
    )

    await create_log(
        session,
        log_type,
        moderator,
        edit.id,
    )

    await session.commit()

    await update_edit_stats(session, edit)

    return edit


async def create_pending_edit(
    session: AsyncSession,
    content_type: EditContentTypeEnum,
    content: Person | Anime | Character,
    args: EditArgs,
    author: User,
) -> AnimeEdit:
    """Create edit for given content with pending status"""

    edit_model = CONTENT_TYPE_TO_EDIT_MODEL[content_type]

    is_character = isinstance(content, Character)
    before = {}
    after = {}

    # In the new flow, when a moderator opens a character edit proposal,
    # they compare the proposed changes against the "live" data - the actual
    # fields in the `characters` table.
    # Therefore, there is no reason to save the "before" state.
    # Merge strategy: Last-wins.
    if not is_character:
        before = calculate_before(content, args.after)
        after = args.after

    now = utcnow()

    edit = edit_model(
        **{
            "status": constants.EDIT_PENDING,
            "description": args.description,
            "content_type": content_type,
            "content_id": content.id,
            "after": after,
            "author": author,
            "before": before,
            "created": now,
            "updated": now,
        }
    )

    edit.content_preview = generate_content_preview(
        content_type,
        content,
    )

    session.add(edit)

    if is_character:
        await session.flush()
        await save_proposal(session, edit, content, args.after, args.base)

    await session.commit()

    # If user marked edit as auto accept we should do that
    if args.auto:
        await session.refresh(edit)
        await accept_pending_edit(
            session, edit, author, constants.LOG_EDIT_ACCEPT_AUTO
        )

    else:
        await create_log(
            session,
            constants.LOG_EDIT_CREATE,
            author,
            edit.id,
        )

        await session.commit()

    # This step is needed to load content relation for slug
    await session.refresh(edit)

    return edit


async def deny_pending_edit(
    session: AsyncSession,
    edit: Edit,
    moderator: User,
) -> Edit:
    """Deny pending edit"""

    if isinstance(edit.content, Character):
        await freeze_character_edit(session, edit)
        await release_edit_images(session, edit)

    edit.status = constants.EDIT_DENIED
    edit.moderator = moderator
    edit.updated = utcnow()

    session.add(edit)

    await create_log(
        session,
        constants.LOG_EDIT_DENY,
        moderator,
        edit.id,
    )

    await session.commit()

    await update_edit_stats(session, edit)

    return edit


async def content_todo_total(
    session: AsyncSession,
    content_type: EditContentToDoEnum,
    todo_type: ContentToDoEnum,
):
    match content_type:
        case constants.CONTENT_ANIME:
            content_type = Anime
        case constants.CONTENT_MANGA:
            content_type = Manga
        case constants.CONTENT_NOVEL:
            content_type = Novel

    query = select(func.count(content_type.id)).filter(
        ~content_type.media_type.in_([constants.MEDIA_TYPE_MUSIC]),
        content_type.deleted == False,  # noqa: E712
    )

    if todo_type == constants.TODO_TITLE_UA:
        query = query.filter(content_type.title_ua == None)  # noqa: E711

    if todo_type == constants.TODO_SYNOPSIS_UA:
        query = query.filter(content_type.synopsis_ua == None)  # noqa: E711

    return await session.scalar(query)


async def content_todo(
    session: AsyncSession,
    content_type: EditContentToDoEnum,
    todo_type: ContentToDoEnum,
    request_user: User | None,
    limit: int,
    offset: int,
):
    match content_type:
        case constants.CONTENT_ANIME:
            content_type = Anime
            option = AnimeWatch
        case constants.CONTENT_MANGA:
            content_type = Manga
            option = MangaRead
        case constants.CONTENT_NOVEL:
            content_type = Novel
            option = NovelRead

    # Load request user watch statuses here
    load_options = [
        joinedload(
            content_type.read if content_type != Anime else content_type.watch
        ),
        with_loader_criteria(
            option,
            option.user_id == request_user.id if request_user else None,
        ),
    ]

    query = select(content_type).filter(
        ~content_type.media_type.in_([constants.MEDIA_TYPE_MUSIC]),
        content_type.deleted == False,  # noqa: E712
    )

    if todo_type == constants.TODO_TITLE_UA:
        query = query.filter(content_type.title_ua == None)  # noqa: E711

    if todo_type == constants.TODO_SYNOPSIS_UA:
        query = query.filter(content_type.synopsis_ua == None)  # noqa: E711

    return await session.scalars(
        query.order_by(
            desc(content_type.score),
            desc(content_type.scored_by),
            desc(content_type.content_id),
        )
        .options(*load_options)
        .limit(limit)
        .offset(offset)
    )


async def count_created_edit_limit(session: AsyncSession, user: User) -> int:
    return await session.scalar(
        select(func.count())
        .filter(
            Log.log_type.in_(
                [
                    constants.LOG_EDIT_CREATE,
                ]
            )
        )
        .filter(Log.created > round_datetime(utcnow(), minutes=5))
        .filter(Log.user == user)
    )


async def count_update_edit_limit(session: AsyncSession, user: User) -> int:
    return await session.scalar(
        select(func.count())
        .filter(
            Log.log_type.in_(
                [
                    constants.LOG_EDIT_UPDATE,
                ]
            )
        )
        .filter(Log.created > round_datetime(utcnow(), minutes=5))
        .filter(Log.user == user)
    )


#############
### ANIME ###
#############


async def get_todo_anime_list(
    session: AsyncSession,
    limit: int,
    offset: int,
    search: AnimeTodoArgs,
    filter_ids: list[str],
) -> tuple[int, ScalarResult[Anime]]:
    and_filters, or_filters = todo_anime_filters(search)
    filters = [*and_filters]

    if filter_ids:
        filters.append(Anime.content_id.in_(filter_ids))

    if or_filters:
        filters.append(or_(*or_filters))

    total = await session.scalar(select(func.count(Anime.id)).filter(*filters))

    if not total:
        return 0, []

    data = await session.scalars(
        select(Anime)
        .filter(*filters)
        .order_by(
            *build_order_by(
                search.sort,
                order_mapping={
                    "title_original": Anime.title_ja,
                    "title_ua": Anime.title_ua,
                    "title_en": Anime.title_en,
                    "start_date": Anime.start_date,
                    "media_type": Anime.media_type,
                },
                tiebreaker=asc(Anime.id),
                nullable=[
                    "title_ua",
                    "title_en",
                    "title_original",
                    "start_date",
                ],
            )
        )
        .limit(limit)
        .offset(offset)
    )

    return total, data


def todo_anime_filters(search: AnimeTodoArgs) -> tuple[list, list]:
    and_filters = [Anime.deleted == False]
    or_filters = []

    if search.media_type:
        and_filters.append(Anime.media_type.in_(search.media_type))
    else:
        # Exclude music by default for backward compatibility with the
        # previous API endpoint @router.get("/todo/{content_type}/{todo_type}")
        # NOTE: Probably redundant, need check with the moderation team
        and_filters.append(~Anime.media_type.in_([constants.MEDIA_TYPE_MUSIC]))

    if search.mal_id is not None:
        and_filters.append(Anime.mal_id == search.mal_id)

    todo_field_columns = {
        "title_ua": Anime.title_ua,
        "title_en": Anime.title_en,
        "title_original": Anime.title_ja,
        "synopsis_ua": Anime.synopsis_ua,
        "synopsis_en": Anime.synopsis_en,
    }

    for entry in search.fields:
        negative = entry.startswith("-")
        column = todo_field_columns[entry[1:] if negative else entry]
        and_filters.append(
            and_(column != None, column != "")  # noqa: E711
            if negative
            else or_(column == None, column == "")  # noqa: E711
        )

    if not search.fields:
        or_filters = [
            or_(Anime.title_ua == None, Anime.title_ua == ""),  # noqa: E711
            or_(Anime.title_en == None, Anime.title_en == ""),  # noqa: E711
            or_(Anime.title_ja == None, Anime.title_ja == ""),  # noqa: E711
            or_(Anime.synopsis_ua == None, Anime.synopsis_ua == ""),  # noqa: E711
            or_(Anime.synopsis_en == None, Anime.synopsis_en == ""),  # noqa: E711
        ]

    if search.status:
        and_filters.append(Anime.status.in_(search.status))

    if search.rating:
        and_filters.append(Anime.rating.in_(search.rating))

    if search.season:
        and_filters.append(Anime.season.in_(search.season))

    if search.years[0] is not None:
        and_filters.append(Anime.year >= search.years[0])

    if search.years[1] is not None:
        and_filters.append(Anime.year <= search.years[1])

    if search.genres:
        include_genres = []
        exclude_genres = []

        for genre_slug in search.genres:
            if genre_slug.startswith("-"):
                exclude_genres.append(genre_slug[1:])
            else:
                include_genres.append(genre_slug)

        if include_genres:
            and_filters.append(
                and_(
                    *[
                        Anime.genres.any(Genre.slug == slug)
                        for slug in include_genres
                    ]
                )
            )

        if exclude_genres:
            and_filters.append(
                and_(
                    *[
                        ~Anime.genres.any(Genre.slug == slug)
                        for slug in exclude_genres
                    ]
                )
            )

    if search.studios:
        and_filters.append(Anime.studios.any(Company.slug.in_(search.studios)))

    return and_filters, or_filters

#############
### MANGA ###
#############

async def get_todo_manga_list(
    session: AsyncSession,
    limit: int,
    offset: int,
    search: MangaTodoArgs,
    filter_ids: list[str],
) -> tuple[int, ScalarResult[Manga]]:
    and_filters, or_filters = todo_manga_filters(search)
    filters = [*and_filters]

    if filter_ids:
        filters.append(Manga.content_id.in_(filter_ids))

    if or_filters:
        filters.append(or_(*or_filters))

    total = await session.scalar(select(func.count(Manga.id)).filter(*filters))

    if not total:
        return 0, []

    data = await session.scalars(
        select(Manga)
        .filter(*filters)
        .order_by(
            *build_order_by(
                search.sort,
                order_mapping={
                    "title_original": Manga.title_original,
                    "title_ua": Manga.title_ua,
                    "title_en": Manga.title_en,
                    "start_date": Manga.start_date,
                    "media_type": Manga.media_type,
                },
                tiebreaker=asc(Manga.id),
                nullable=[
                    "title_ua",
                    "title_en",
                    "title_original",
                    "start_date",
                ],
            )
        )
        .limit(limit)
        .offset(offset)
    )

    return total, data


def todo_manga_filters(search: MangaTodoArgs) -> tuple[list, list]:
    and_filters = [Manga.deleted == False]
    or_filters = []

    if search.media_type:
        and_filters.append(Manga.media_type.in_(search.media_type))

    if search.mal_id is not None:
        and_filters.append(Manga.mal_id == search.mal_id)

    todo_field_columns = {
        "title_ua": Manga.title_ua,
        "title_en": Manga.title_en,
        "title_original": Manga.title_original,
        "synopsis_ua": Manga.synopsis_ua,
        "synopsis_en": Manga.synopsis_en,
    }

    for entry in search.fields:
        negative = entry.startswith("-")
        column = todo_field_columns[entry[1:] if negative else entry]
        and_filters.append(
            and_(column != None, column != "")  # noqa: E711
            if negative
            else or_(column == None, column == "")  # noqa: E711
        )

    if not search.fields:
        or_filters = [
            or_(Manga.title_ua == None, Manga.title_ua == ""),  # noqa: E711
            or_(Manga.title_en == None, Manga.title_en == ""),  # noqa: E711
            or_(Manga.title_original == None, Manga.title_original == ""),  # noqa: E711
            or_(Manga.synopsis_ua == None, Manga.synopsis_ua == ""),  # noqa: E711
            or_(Manga.synopsis_en == None, Manga.synopsis_en == ""),  # noqa: E711
        ]

    if search.status:
        and_filters.append(Manga.status.in_(search.status))

    if search.years[0] is not None:
        and_filters.append(Manga.year >= search.years[0])

    if search.years[1] is not None:
        and_filters.append(Manga.year <= search.years[1])

    if search.genres:
        include_genres = []
        exclude_genres = []

        for genre_slug in search.genres:
            if genre_slug.startswith("-"):
                exclude_genres.append(genre_slug[1:])
            else:
                include_genres.append(genre_slug)

        if include_genres:
            and_filters.append(
                and_(
                    *[
                        Manga.genres.any(Genre.slug == slug)
                        for slug in include_genres
                    ]
                )
            )

        if exclude_genres:
            and_filters.append(
                and_(
                    *[
                        ~Manga.genres.any(Genre.slug == slug)
                        for slug in exclude_genres
                    ]
                )
            )

    if search.magazines:
        and_filters.append(
            Manga.magazines.any(Magazine.slug.in_(search.magazines))
        )

    return and_filters, or_filters


#############
### NOVEL ###
#############


async def get_todo_novel_list(
    session: AsyncSession,
    limit: int,
    offset: int,
    search: NovelTodoArgs,
    filter_ids: list[str],
) -> tuple[int, ScalarResult[Novel]]:
    and_filters, or_filters = todo_novel_filters(search)
    filters = [*and_filters]

    if filter_ids:
        filters.append(Novel.content_id.in_(filter_ids))

    if or_filters:
        filters.append(or_(*or_filters))

    total = await session.scalar(select(func.count(Novel.id)).filter(*filters))

    if not total:
        return 0, []

    data = await session.scalars(
        select(Novel)
        .filter(*filters)
        .order_by(
            *build_order_by(
                search.sort,
                order_mapping={
                    "title_original": Novel.title_original,
                    "title_ua": Novel.title_ua,
                    "title_en": Novel.title_en,
                    "start_date": Novel.start_date,
                    "media_type": Novel.media_type,
                },
                tiebreaker=asc(Novel.id),
                nullable=[
                    "title_ua",
                    "title_en",
                    "title_original",
                    "start_date",
                ],
            )
        )
        .limit(limit)
        .offset(offset)
    )

    return total, data


def todo_novel_filters(search: NovelTodoArgs) -> tuple[list, list]:
    and_filters = [Novel.deleted == False]
    or_filters = []

    if search.media_type:
        and_filters.append(Novel.media_type.in_(search.media_type))

    if search.mal_id is not None:
        and_filters.append(Novel.mal_id == search.mal_id)

    todo_field_columns = {
        "title_ua": Novel.title_ua,
        "title_en": Novel.title_en,
        "title_original": Novel.title_original,
        "synopsis_ua": Novel.synopsis_ua,
        "synopsis_en": Novel.synopsis_en,
    }

    for entry in search.fields:
        negative = entry.startswith("-")
        column = todo_field_columns[entry[1:] if negative else entry]
        and_filters.append(
            and_(column != None, column != "")  # noqa: E711
            if negative
            else or_(column == None, column == "")  # noqa: E711
        )

    if not search.fields:
        or_filters = [
            or_(Novel.title_ua == None, Novel.title_ua == ""),  # noqa: E711
            or_(Novel.title_en == None, Novel.title_en == ""),  # noqa: E711
            or_(Novel.title_original == None, Novel.title_original == ""),  # noqa: E711
            or_(Novel.synopsis_ua == None, Novel.synopsis_ua == ""),  # noqa: E711
            or_(Novel.synopsis_en == None, Novel.synopsis_en == ""),  # noqa: E711
        ]

    if search.status:
        and_filters.append(Novel.status.in_(search.status))

    if search.years[0] is not None:
        and_filters.append(Novel.year >= search.years[0])

    if search.years[1] is not None:
        and_filters.append(Novel.year <= search.years[1])

    if search.genres:
        include_genres = []
        exclude_genres = []

        for genre_slug in search.genres:
            if genre_slug.startswith("-"):
                exclude_genres.append(genre_slug[1:])
            else:
                include_genres.append(genre_slug)

        if include_genres:
            and_filters.append(
                and_(
                    *[
                        Novel.genres.any(Genre.slug == slug)
                        for slug in include_genres
                    ]
                )
            )

        if exclude_genres:
            and_filters.append(
                and_(
                    *[
                        ~Novel.genres.any(Genre.slug == slug)
                        for slug in exclude_genres
                    ]
                )
            )

    if search.magazines:
        and_filters.append(
            Novel.magazines.any(Magazine.slug.in_(search.magazines))
        )

    return and_filters, or_filters


###############
### PERSONS ###
###############


async def get_todo_person_list(
    session: AsyncSession,
    limit: int,
    offset: int,
    search: PersonTodoArgs,
    filter_slugs: list[str],
) -> tuple[int, ScalarResult[Person]]:
    and_filters, or_filters = todo_person_filters(search)
    filters = [*and_filters]

    if filter_slugs:
        filters.append(Person.slug.in_(filter_slugs))

    if or_filters:
        filters.append(or_(*or_filters))

    count_query = select(func.count(Person.id))
    query = select(Person)

    if search.content_type and search.content_slug:
        content_joins = {
            EditContentToDoEnum.content_anime: (
                AnimeStaff,
                AnimeStaff.anime_id,
                Anime,
            ),
            EditContentToDoEnum.content_manga: (
                MangaAuthor,
                MangaAuthor.manga_id,
                Manga,
            ),
            EditContentToDoEnum.content_novel: (
                NovelAuthor,
                NovelAuthor.novel_id,
                Novel,
            ),
        }
        model, column, content_model = content_joins[search.content_type]
        content_id_subquery = (
            select(content_model.id)
            .filter(content_model.slug == search.content_slug)
            .scalar_subquery()
        )
        join_condition = and_(
            model.person_id == Person.id, column == content_id_subquery
        )

        count_query = count_query.join(model, join_condition)
        query = query.join(model, join_condition)

    total = await session.scalar(count_query.filter(*filters))

    if not total:
        return 0, []

    data = await session.scalars(
        query.filter(*filters)
        .order_by(Person.id)
        .limit(limit)
        .offset(offset)
    )

    return total, data


def todo_person_filters(search: PersonTodoArgs) -> tuple[list, list]:
    and_filters, or_filters = [], []

    if search.name_ua:
        and_filters.append(Person.name_ua == None)                  # noqa: E711

    if search.name_en:
        and_filters.append(Person.name_en == None)                  # noqa: E711

    if search.name_original:
        and_filters.append(Person.name_native == None)              # noqa: E711

    if not any([
        search.name_ua,
        search.name_en,
        search.name_original,
    ]):
        or_filters = [
            Person.name_ua == None,                                 # noqa: E711
            Person.name_en == None,                                 # noqa: E711
            Person.name_native == None,                             # noqa: E711
        ]

    return and_filters, or_filters


##################
### CHARACTERS ###
#################   


async def get_character_media(session: AsyncSession, character: Character):
    result = await session.scalars(
        select(CharacterMedia)
        .filter(CharacterMedia.character_id == character.id)
        .order_by(CharacterMedia.position)
    )

    return result.all()


async def get_character_relations(session: AsyncSession, character: Character):
    result = await session.scalars(
        select(CharacterRelation)
        .filter(CharacterRelation.character_id == character.id)
        .options(joinedload(CharacterRelation.related))
        .order_by(CharacterRelation.position, CharacterRelation.id)
    )

    return result.all()


async def get_sheet(session: AsyncSession, character: Character) -> dict:
    """Return everything what can be changed in the character"""

    sheet = {}

    for field in constants.CHARACTER_BASE_FIELDS:
        sheet[field] = getattr(character, field)

    for field, model in FIRST_CONTENT_APPEARANCE_TO_MODEL.items():
        title_id = getattr(character, f"{field}_id")

        if title_id is None:
            sheet[field] = None
            continue

        slug = await session.scalar(
            select(model.slug).filter(model.id == title_id)
        )

        sheet[field] = {
            "appearance_note": getattr(character, f"{field}_note"),
            "slug": slug,
        }

    sheet["external"] = character.external
    sheet["details"] = character.details
    sheet["media"] = []
    sheet["relations"] = []

    for entry in await get_character_media(session, character):
        sheet["media"].append(
            {
                "spoiler": entry.spoiler,
                "url": entry.url,
                "title": entry.title,
            }
        )

    for entry in await get_character_relations(session, character):
        sheet["relations"].append(
            {
                "character_role": entry.character_role,
                "related_role": entry.related_role,
                "slug": entry.related.slug,
                "spoiler": entry.spoiler,
            }
        )

    sheet["article"] = character.article
    sheet["image"] = character.custom_image

    return sheet


async def get_characters_by_slugs(
    session: AsyncSession, slugs: list[str]
) -> dict[str, Character]:
    result = await session.scalars(
        select(Character).filter(
            Character.orphan == False,  # noqa: E712
            Character.slug.in_(slugs),
        )
    )

    return {character.slug: character for character in result}


def get_character_title_ids(link, link_id, character: Character):
    """Titles of one content type the character appears in"""

    return select(link_id).filter(link.character_id == character.id)


def get_character_franchise_ids(character: Character):
    """Franchises of all titles the character appears in"""

    queries = []

    for model, link, link_id in CHARACTER_TITLE_JOIN_MODELS:
        title_ids = get_character_title_ids(link, link_id, character)

        queries.append(
            select(model.franchise_id).filter(
                model.id.in_(title_ids),
                model.franchise_id.is_not(None),
            )
        )

    return union(*queries)


def get_franchise_title_ids(model, link, link_id, character, franchise_ids):
    """Titles of the character's franchises and the character's own titles"""

    title_ids = get_character_title_ids(link, link_id, character)

    return select(model.id).filter(
        model.deleted == False,  # noqa: E712
        or_(
            model.franchise_id.in_(franchise_ids),
            model.id.in_(title_ids),
        ),
    )


async def get_franchise_character_ids(
    session: AsyncSession, character: Character, slugs: list[str]
) -> set[int]:
    """Characters among the slugs which share a franchise or a title with the character"""

    franchise_ids = get_character_franchise_ids(character)
    queries = []

    for model, link, link_id in CHARACTER_TITLE_JOIN_MODELS:
        title_ids = get_franchise_title_ids(
            model, link, link_id, character, franchise_ids
        )

        queries.append(
            select(link.character_id).filter(link_id.in_(title_ids))
        )

    character_ids = union(*queries)

    result = await session.scalars(
        select(Character.id).filter(
            Character.slug.in_(slugs),
            Character.id.in_(character_ids),
        )
    )

    return set(result)


async def get_image_cache(
    session: AsyncSession, urls: set[str]
) -> dict[str, Image]:
    image_cache = {}

    for image in await get_images(session, list(urls)):
        image_cache[image.url] = image

    return image_cache


async def get_detail_titles(session: AsyncSession, details: list[dict]) -> dict:
    """Return existing titles used in the details"""

    keys = get_content_keys(details)
    titles = {}

    for content_type, model in CONTENT_TO_MODEL.items():
        slugs = [slug for key_type, slug in keys if key_type == content_type]

        if len(slugs) == 0:
            continue

        result = await session.scalars(
            select(model).filter(
                model.deleted == False,  # noqa: E712
                model.slug.in_(slugs),
            )
        )

        for title in result:
            titles[(content_type, title.slug)] = title

    return titles


async def save_media(
    session: AsyncSession,
    character: Character,
    media: list[dict],
    image_cache: dict[str, Image],
):
    existing = {}
    urls = []

    for entry in await get_character_media(session, character):
        existing[entry.url] = entry

    for item in media:
        urls.append(item["url"])

    for url, entry in existing.items():
        if url not in urls:
            await session.delete(entry)

    for position, item in enumerate(media):
        entry = existing.get(item["url"])

        if entry is None:
            entry = CharacterMedia(
                **{
                    **get_media_values(item, image_cache),
                    "character_id": character.id,
                }
            )

            session.add(entry)

        entry.spoiler = item["spoiler"]
        entry.title = item["title"]
        entry.position = position


async def save_relations(
    session: AsyncSession, character: Character, relations: list[dict]
):
    slugs = [relation["slug"] for relation in relations]
    characters = await get_characters_by_slugs(session, slugs)
    existing = {}
    saved = set()

    for entry in await get_character_relations(session, character):
        existing[(entry.related.slug, entry.related_role)] = entry

    for position, relation in enumerate(relations):
        key = (relation["slug"], relation["related_role"])
        entry = existing.get(key)
        saved.add(key)

        if entry is None:
            # Character may have disappeared while edit was pending
            if relation["slug"] not in characters:
                continue

            entry = CharacterRelation(
                **{
                    "related_id": characters[relation["slug"]].id,
                    "related_role": relation["related_role"],
                    "character_id": character.id,
                }
            )

            session.add(entry)

        entry.character_role = relation["character_role"]
        entry.spoiler = relation["spoiler"]
        entry.position = position

    for key, entry in existing.items():
        if key not in saved:
            await session.delete(entry)


async def save_sheet(
    session: AsyncSession,
    character: Character,
    sheet: dict,
    image_cache: dict[str, Image],
):
    for field in constants.CHARACTER_BASE_FIELDS:
        setattr(character, field, sheet[field])

    for field, model in FIRST_CONTENT_APPEARANCE_TO_MODEL.items():
        title = sheet[field]
        appearance_note = None
        title_id = None

        if title is not None:
            appearance_note = title["appearance_note"]

            title_id = await session.scalar(
                select(model.id).filter(model.slug == title["slug"])
            )

        setattr(character, f"{field}_note", appearance_note)
        setattr(character, f"{field}_id", title_id)

    await save_media(session, character, sheet["media"], image_cache)
    await save_relations(session, character, sheet["relations"])

    character.article = sheet["article"]
    character.external = sheet["external"]
    character.details = sheet["details"]

    # Original image is shown when there is no uploaded one
    custom_image = None

    if sheet["image"] is not None:
        custom_image = image_cache[sheet["image"]]

    character.custom_image_relation = custom_image



async def get_proposal(
    session: AsyncSession,
    character: Character,
    after: dict,
    client_base: dict | None,
    stored_base: dict | None = None,
) -> tuple[dict, dict]:
    """Return base and full sheet with proposed changes"""

    base = await get_sheet(session, character)

    # Form may have been opened before someone else's edit was accepted
    if client_base is not None:
        base = {**base, **client_base}

    # Pending edit keeps values its author has started from
    if stored_base is not None:
        base = {**base, **stored_base}

    return base, {**base, **after}


async def save_proposal(
    session: AsyncSession,
    edit: CharacterEdit,
    character: Character,
    after: dict,
    client_base: dict | None,
):
    """Store only changed fields of the character sheet in the edit"""

    stored_base = None
    old_urls = set()

    # Pending edit is being updated
    if len(edit.before) > 0:
        stored_base = edit.before

        _, old_sheet = await get_proposal(
            session, character, edit.after, None, stored_base
        )

        old_urls = get_sheet_image_urls(old_sheet)

    base, sheet = await get_proposal(
        session, character, after, client_base, stored_base
    )

    image_cache = await get_image_cache(session, get_sheet_image_urls(sheet))
    attach_images_to_edit(image_cache.values(), edit)
    edit.before, edit.after = get_changes(base, sheet)

    # Only images uploaded for this edit can be deleted here
    removed_urls = old_urls - get_sheet_image_urls(sheet)
    removed = await get_image_cache(session, removed_urls)

    for image in removed.values():
        if is_attached(image, constants.CONTENT_SYSTEM_EDIT, edit.id):
            image.deletion_request = True


async def get_edit_sheets(
    session: AsyncSession, character: Character, edit: CharacterEdit
) -> tuple[dict, dict]:
    """Return values author has started from and values author wants"""

    current = await get_sheet(session, character)

    base = {**current, **edit.before}
    sheet = {**base, **edit.after}

    return base, sheet


async def get_merged_sheet(
    session: AsyncSession,
    character: Character,
    base: dict,
    sheet: dict,
    lock: bool = False,
) -> tuple[dict, dict, dict[str, Image]]:
    """Return current sheet, sheet with merged changes and its images"""

    query = (
        select(Character)
        .filter(Character.id == character.id)
        .execution_options(populate_existing=True)
    )

    # Lock the character until the changes are merged into it
    if lock:
        query = query.with_for_update(of=Character)

    character = await session.scalar(query)
    current = await get_sheet(session, character)

    # Merge changes into current sheet and leave out deleted images
    result = merge_sheets(base, sheet, current)
    image_cache = await get_image_cache(session, get_sheet_image_urls(result))
    missing = set()

    for url in get_sheet_image_urls(result):
        image = image_cache.get(url)

        if image is None or image.deleted is not None:
            missing.add(url)

    if len(missing) > 0:
        media = []

        for entry in result["media"]:
            if entry["url"] not in missing:
                media.append(entry)

        result["media"] = media

        if result["article"] is not None:
            document = remove_document_images(result["article"], missing)
            result["article"] = document or None

        if result["image"] in missing:
            result["image"] = None

    return current, result, image_cache


async def accept_character_edit(session: AsyncSession, edit: CharacterEdit):
    character = edit.content
    base, sheet = await get_edit_sheets(session, character, edit)

    current, result, image_cache = await get_merged_sheet(
        session, character, base, sheet, lock=True
    )

    before, after = get_changes(current, result)

    current_urls = get_sheet_image_urls(current)
    result_urls = get_sheet_image_urls(result)
    removed = await get_image_cache(session, current_urls - result_urls)

    for url in result_urls:
        image = image_cache[url]
        image.deletion_request = False

        attach_image(image, constants.CONTENT_CHARACTER, character.id)

    for image in removed.values():
        image.deletion_request = True

    # Images of the edit which were left out by the merge are not needed
    await release_edit_images(session, edit)

    await save_sheet(session, character, result, image_cache)

    character.needs_search_update = True
    edit.before = before
    edit.after = after


async def release_edit_images(session: AsyncSession, edit: CharacterEdit):
    """Images uploaded for the edit and not used by the character are not needed"""

    images = await session.scalars(
        select(Image).filter(
            Image.attachment_content_type == constants.CONTENT_SYSTEM_EDIT,
            Image.attachment_content_id == edit.id,
        )
    )

    for image in images:
        image.deletion_request = True


async def freeze_character_edit(session: AsyncSession, edit: CharacterEdit):
    """Store changes the way moderators see them, before edit is finished"""

    # Pending edit is compared with the live character, finished edit
    # is shown only from its own before and after, so they must not change
    character = edit.content
    base, sheet = await get_edit_sheets(session, character, edit)

    current, result, _ = await get_merged_sheet(
        session, character, base, sheet
    )

    before, after = get_changes(current, result)

    # Live character already has every change, keep what was proposed
    if len(after) == 0:
        return

    edit.before = before
    edit.after = after


async def get_todo_character_list(
    session: AsyncSession,
    limit: int,
    offset: int,
    search: CharacterTodoArgs,
    filter_slugs: list[str],
) -> tuple[int, ScalarResult[Character]]:
    and_filters, or_filters = todo_character_filters(search)
    filters = [*and_filters]

    if filter_slugs:
        filters.append(Character.slug.in_(filter_slugs))

    if or_filters:
        filters.append(or_(*or_filters))

    count_query = select(func.count(Character.id))
    query = select(Character)

    if search.content_type and search.content_slug:
        content_joins = {
            EditContentToDoEnum.content_anime: (
                AnimeCharacter,
                AnimeCharacter.anime_id,
                Anime,
            ),
            EditContentToDoEnum.content_manga: (
                MangaCharacter,
                MangaCharacter.manga_id,
                Manga,
            ),
            EditContentToDoEnum.content_novel: (
                NovelCharacter,
                NovelCharacter.novel_id,
                Novel,
            ),
        }
        model, column, content_model = content_joins[search.content_type]
        content_id_subquery = (
            select(content_model.id)
            .filter(content_model.slug == search.content_slug)
            .scalar_subquery()
        )
        join_condition = and_(
            model.character_id == Character.id, column == content_id_subquery
        )

        count_query = count_query.join(model, join_condition)
        query = query.join(model, join_condition)

    total = await session.scalar(count_query.filter(*filters))

    if not total:
        return 0, []

    data = await session.scalars(
        query.filter(*filters)
        .order_by(Character.id)
        .limit(limit)
        .offset(offset)
    )

    return total, data


def todo_character_filters(search: CharacterTodoArgs) -> tuple[list, list]:
    and_filters, or_filters = [], []

    # TODO: Description will be moved to the "article" field over time
    no_description = and_(
        Character.description_ua.is_(None),
        Character.article.is_(None),
    )

    if search.name_ua:
        and_filters.append(Character.name_ua == None)               # noqa: E711

    if search.name_en:
        and_filters.append(Character.name_en == None)               # noqa: E711

    if search.name_original:
        and_filters.append(Character.name_ja == None)               # noqa: E711

    if search.description_ua:
        and_filters.append(no_description)

    if not any([
        search.name_ua,
        search.name_en,
        search.name_original,
        search.description_ua,
    ]):
        or_filters = [
            Character.name_ua == None,                              # noqa: E711
            Character.name_en == None,                              # noqa: E711
            Character.name_ja == None,                              # noqa: E711
            no_description,
        ]

    return and_filters, or_filters
