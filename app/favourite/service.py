from app.common.service.collections import collections_load_options
from sqlalchemy import select, desc, case, func, or_, ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import with_loader_criteria
from .schemas import FavouriteContentTypeEnum
from sqlalchemy.orm import with_expression
from sqlalchemy.orm import joinedload
from app.utils import utcnow
from app import constants

from app.service import (
    content_type_to_content_class,
    get_followed_user_ids,
    insert_or_skip,
    create_log,
)

from app.models import (
    CollectionFavourite,
    CharacterFavourite,
    PersonFavourite,
    AnimeFavourite,
    MangaFavourite,
    NovelFavourite,
    AnimeWatch,
    Collection,
    Favourite,
    MangaRead,
    NovelRead,
    Anime,
    Manga,
    Novel,
    User,
)


content_type_to_favourite_class = {
    constants.CONTENT_COLLECTION: CollectionFavourite,
    constants.CONTENT_CHARACTER: CharacterFavourite,
    constants.CONTENT_PERSON: PersonFavourite,
    constants.CONTENT_ANIME: AnimeFavourite,
    constants.CONTENT_MANGA: MangaFavourite,
    constants.CONTENT_NOVEL: NovelFavourite,
}


async def get_favourite(
    session: AsyncSession,
    content_type: FavouriteContentTypeEnum,
    content: Anime,
    user: User,
) -> Favourite | None:
    favourite_model = content_type_to_favourite_class[content_type]
    return await session.scalar(
        select(favourite_model).filter(
            favourite_model.content_id == content.id,
            favourite_model.user == user,
        )
    )


async def create_favourite(
    session: AsyncSession,
    content_type: FavouriteContentTypeEnum,
    content: Anime,
    user: User,
) -> Favourite | None:
    favourite_model = content_type_to_favourite_class[content_type]

    # Parallel requests may get here at the same time
    # so unique index decides which one adds the favourite
    if not (
        favourite := await insert_or_skip(
            session,
            favourite_model,
            ["content_type", "content_id", "user_id"],
            {
                "content_type": content_type,
                "content_id": content.id,
                "user_id": user.id,
                "created": utcnow(),
            },
        )
    ):
        return None

    await create_log(
        session,
        constants.LOG_FAVOURITE,
        user,
        content.id,
        {"content_type": content_type},
    )

    await session.commit()

    return favourite


async def delete_favourite(session: AsyncSession, favourite: Favourite):
    await session.delete(favourite)

    await create_log(
        session,
        constants.LOG_FAVOURITE_REMOVE,
        favourite.user,
        favourite.content_id,
        {"content_type": favourite.content_type},
    )

    await session.commit()


def visible_collections_filter(request_user: User | None):
    # Private collections are visible only to their author
    visible = Collection.visibility.in_(
        [constants.COLLECTION_PUBLIC, constants.COLLECTION_UNLISTED]
    )

    if not request_user:
        return visible

    return or_(visible, Collection.author_id == request_user.id)


async def get_user_favourite_list(
    session: AsyncSession,
    content_type: FavouriteContentTypeEnum,
    user: User,
    request_user: User | None,
    limit: int,
    offset: int,
) -> ScalarResult[Favourite]:
    # At some point I decided that best approach for favourite would be
    # to return list of content with some extra metadata (created/order)
    # instead of returning list of favourite entries with content loaded.
    # Some parts of it way to hackish for my taste so eventually this
    # should be rewritten into something better.
    # (Who am I lying to? This piece of code will stay here forever xD).

    favourite_model = content_type_to_favourite_class[content_type]
    content_model = content_type_to_content_class[content_type]

    query = (
        select(content_model)
        .join(
            favourite_model,
            favourite_model.content_id == content_model.id,
        )
        .filter(favourite_model.user == user)
    )

    if content_type == constants.CONTENT_ANIME:
        query = query.filter(
            content_model.deleted == False,  # noqa: E712
        )

        query = query.options(
            joinedload(Anime.watch),
            with_loader_criteria(
                AnimeWatch,
                (
                    AnimeWatch.user_id == request_user.id
                    if request_user
                    else None
                ),
            ),
        )

    if content_type == constants.CONTENT_MANGA:
        query = query.filter(
            content_model.deleted == False,  # noqa: E712
        )

        query = query.options(
            joinedload(Manga.read),
            with_loader_criteria(
                MangaRead,
                (
                    MangaRead.user_id == request_user.id
                    if request_user
                    else None
                ),
            ),
        )

    if content_type == constants.CONTENT_NOVEL:
        query = query.filter(
            content_model.deleted == False,  # noqa: E712
        )

        query = query.options(
            joinedload(Novel.read),
            with_loader_criteria(
                NovelRead,
                (
                    NovelRead.user_id == request_user.id
                    if request_user
                    else None
                ),
            ),
        )

    # Orphan characters have no page and can't be removed from favourites
    if content_type == constants.CONTENT_CHARACTER:
        query = query.filter(
            content_model.orphan == False,  # noqa: E712
        )

    if content_type == constants.CONTENT_COLLECTION:
        query = query.filter(
            Collection.deleted == False,  # noqa: E712
        )

        followed_user_ids = await get_followed_user_ids(session, request_user)

        query = query.options(
            joinedload(Collection.author).with_expression(
                User.is_followed,
                case((User.id.in_(followed_user_ids), True), else_=False),
            )
        )

        query = query.filter(visible_collections_filter(request_user))

        query = collections_load_options(query, request_user, True)

    return await session.scalars(
        query.options(
            with_expression(
                content_model.favourite_created,
                favourite_model.created,
            )
        )
        .order_by(desc(favourite_model.created))
        .limit(limit)
        .offset(offset)
    )


async def get_user_favourite_list_count(
    session: AsyncSession,
    content_type: FavouriteContentTypeEnum,
    user: User,
    request_user: User,
) -> int:
    favourite_model = content_type_to_favourite_class[content_type]
    content_model = content_type_to_content_class[content_type]

    query = (
        select(func.count(content_model.id))
        .join(
            favourite_model,
            favourite_model.content_id == content_model.id,
        )
        .filter(favourite_model.user == user)
    )

    if content_type in [
        constants.CONTENT_COLLECTION,
        constants.CONTENT_ANIME,
        constants.CONTENT_MANGA,
        constants.CONTENT_NOVEL,
    ]:
        query = query.filter(
            content_model.deleted == False,  # noqa: E712
        )

    if content_type == constants.CONTENT_CHARACTER:
        query = query.filter(
            content_model.orphan == False,  # noqa: E712
        )

    if content_type == constants.CONTENT_COLLECTION:
        query = query.filter(visible_collections_filter(request_user))

    return await session.scalar(query)
