from app.common.service.collections import collections_load_options
from app.service import content_type_to_content_class
from app.common.service.sort import build_order_by
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Select
from sqlalchemy.orm import with_expression
from sqlalchemy.orm import joinedload
from sqlalchemy.orm import aliased
from app.utils import utcnow
from app import constants
from uuid import UUID

from app.service import (
    get_followed_user_ids,
    get_user_by_username,
    create_log,
)

from .schemas import (
    CollectionContentAddArgs,
    CollectionsListArgs,
    UserCollectionsArgs,
    CollectionArgs,
)

from sqlalchemy import (
    ScalarResult,
    select,
    delete,
    update,
    func,
    case,
    desc,
    and_,
)

from app.models import (
    CharacterCollectionContent,
    PersonCollectionContent,
    AnimeCollectionContent,
    MangaCollectionContent,
    NovelCollectionContent,
    CollectionContent,
    CollectionComment,
    Collection,
    Character,
    Person,
    Anime,
    Manga,
    Novel,
    Image,
    User,
)


content_type_to_collection_content_class = {
    constants.CONTENT_CHARACTER: CharacterCollectionContent,
    constants.CONTENT_PERSON: PersonCollectionContent,
    constants.CONTENT_ANIME: AnimeCollectionContent,
    constants.CONTENT_MANGA: MangaCollectionContent,
    constants.CONTENT_NOVEL: NovelCollectionContent,
}


def build_collection_order_by(sort: list[str]):
    return build_order_by(
        sort,
        order_mapping={
            "system_ranking": Collection.system_ranking,
            "created": Collection.created,
        },
        tiebreaker=desc(Collection.id),
    )


async def build_collection_content(
    session: AsyncSession, collection: Collection, args: CollectionArgs
):
    content_model = content_type_to_content_class[args.content_type]

    cache = await session.scalars(
        select(content_model).filter(
            content_model.slug.in_([content.slug for content in args.content])
        )
    )

    content_cache = {content.slug: content.id for content in cache}

    return [
        CollectionContent(
            **{
                "content_id": content_cache[content.slug],
                "content_type": args.content_type,
                "comment": content.comment,
                "collection": collection,
                "label": content.label,
                "order": content.order,
            }
        )
        for content in sorted(args.content, key=lambda content: content.order)
    ]


async def count_content(
    session: AsyncSession, content_type: str, slugs: list[str]
) -> int:
    content_model = content_type_to_content_class[content_type]
    return await session.scalar(
        select(func.count(content_model.id)).filter(
            content_model.slug.in_(slugs)
        )
    )


async def collections_list_filter(
    query: Select,
    request_user: User | None,
    args: CollectionsListArgs,
    session: AsyncSession,
):
    visibility = [constants.COLLECTION_PUBLIC, constants.COLLECTION_UNLISTED]

    if args.author:
        author = await get_user_by_username(session, args.author)
        query = query.filter(Collection.author == author)

        # Private collections can be seen only on per user basis
        if author == request_user:
            visibility.append(constants.COLLECTION_PRIVATE)

    if args.content_type:
        query = query.filter(Collection.content_type == args.content_type)

    if len(args.tags) > 0:
        query = query.filter(
            and_(*[Collection.tags.any(name) for name in args.tags])
        )

    if args.only_public:
        visibility = [constants.COLLECTION_PUBLIC]

    # Here we look up for collections with specified content present
    if len(args.content) > 0:
        # Get content model and fetch content ids for provided slugs
        content_model = content_type_to_content_class[args.content_type]
        content_ids = (
            await session.scalars(
                select(content_model.id).filter(
                    content_model.slug.in_(args.content)
                )
            )
        ).all()

        for content_id in content_ids:
            content_alias = aliased(CollectionContent)
            query = query.join(
                content_alias,
                and_(
                    content_alias.collection_id == Collection.id,
                    content_alias.content_id == content_id,
                ),
            )

    query = query.filter(
        Collection.visibility.in_(visibility),
        Collection.deleted == False,  # noqa: E712
    )

    return query


async def get_collections_count(
    session: AsyncSession, request_user: User | None, args: CollectionsListArgs
) -> int:
    query = await collections_list_filter(
        select(func.count(Collection.id)), request_user, args, session
    )

    return await session.scalar(query)


async def get_collections(
    session: AsyncSession,
    request_user: User | None,
    args: CollectionsListArgs,
    limit: int,
    offset: int,
) -> ScalarResult[Collection]:
    followed_user_ids = await get_followed_user_ids(session, request_user)

    query = await collections_list_filter(
        collections_load_options(
            select(Collection).options(
                joinedload(Collection.author).with_expression(
                    User.is_followed,
                    case((User.id.in_(followed_user_ids), True), else_=False),
                )
            ),
            request_user,
            True,
        ),
        request_user,
        args,
        session,
    )

    return await session.scalars(
        query.order_by(*build_collection_order_by(args.sort))
        .limit(limit)
        .offset(offset)
    )


async def get_user_collections_count_all(
    session: AsyncSession, user: User
) -> int:
    return await session.scalar(
        select(func.count(Collection.id)).filter(
            Collection.deleted == False,  # noqa: E712
            Collection.author == user,
        )
    )


async def get_collection(
    session: AsyncSession,
    reference: UUID,
    request_user: User,
):
    collection = await session.scalar(
        select(Collection)
        .options(joinedload(Collection.author))
        .filter(
            Collection.deleted == False,  # noqa: E712
            Collection.id == reference,
        ),
    )

    if (
        collection is not None
        and collection.author != request_user
        and collection.visibility == constants.COLLECTION_PRIVATE
    ):
        return None

    return collection


async def get_collection_display(
    session: AsyncSession, collection: Collection, request_user: User
):
    followed_user_ids = await get_followed_user_ids(session, request_user)

    query = (
        select(Collection)
        .options(
            joinedload(Collection.author).with_expression(
                User.is_followed,
                case((User.id.in_(followed_user_ids), True), else_=False),
            )
        )
        .filter(Collection.id == collection.id)
    )

    return await session.scalar(collections_load_options(query, request_user))


async def create_collection(
    session: AsyncSession,
    args: CollectionArgs,
    user: User,
):
    now = utcnow()

    collection = Collection(
        **{
            "content_type": args.content_type,
            "labels_order": args.labels_order,
            "description": args.description,
            "visibility": args.visibility,
            "entries": len(args.content),
            "spoiler": args.spoiler,
            "title": args.title,
            "nsfw": args.nsfw,
            "tags": args.tags,
            "deleted": False,
            "vote_score": 0,
            "author": user,
            "created": now,
            "updated": now,
        }
    )

    collection_content = await build_collection_content(
        session, collection, args
    )

    session.add_all(collection_content)

    await session.flush()

    await create_log(
        session,
        constants.LOG_COLLECTION_CREATE,
        user,
        collection.id,
        {
            "content_type": args.content_type,
            "labels_order": args.labels_order,
            "description": args.description,
            "visibility": args.visibility,
            "entries": len(args.content),
            "spoiler": args.spoiler,
            "title": args.title,
            "nsfw": args.nsfw,
            "tags": args.tags,
            "content": [
                {
                    "content_id": str(content.content_id),
                    "content_type": content.content_type,
                    "comment": content.comment,
                    "label": content.label,
                    "order": content.order,
                }
                for content in collection_content
            ],
        },
    )

    await session.commit()

    return collection


async def update_collection(
    session: AsyncSession,
    collection: Collection,
    args: CollectionArgs,
    user: User,
):
    before = {}
    after = {}

    for key in [
        "labels_order",
        "description",
        "visibility",
        "spoiler",
        "title",
        "nsfw",
        "tags",
    ]:
        old_value = getattr(collection, key)
        new_value = getattr(args, key)

        if old_value != new_value:
            before[key] = old_value
            setattr(collection, key, new_value)
            after[key] = new_value

    collection.updated = utcnow()
    session.add(collection)

    if len(args.content) > 0:
        collection_content_old = await session.scalars(
            select(CollectionContent)
            .filter(CollectionContent.collection == collection)
            .order_by(CollectionContent.order)
        )

        collection_content = await build_collection_content(
            session, collection, args
        )

        old_content = [
            {
                "content_id": str(content.content_id),
                "content_type": content.content_type,
                "comment": content.comment,
                "label": content.label,
                "order": content.order,
            }
            for content in collection_content_old
        ]

        new_content = [
            {
                "content_id": str(content.content_id),
                "content_type": content.content_type,
                "comment": content.comment,
                "label": content.label,
                "order": content.order,
            }
            for content in collection_content
        ]

        # Only update collection content if it has changed
        if old_content != new_content:
            # Update collection entries count
            collection.entries = len(args.content)

            # First we delete old content
            await session.execute(
                delete(CollectionContent).filter(
                    CollectionContent.collection == collection
                )
            )

            session.add_all(collection_content)

            before["content"] = old_content
            after["content"] = new_content

    if before != {} and after != {}:
        await create_log(
            session,
            constants.LOG_COLLECTION_UPDATE,
            user,
            collection.id,
            {
                "updated_collection": after,
                "old_collection": before,
            },
        )

    # Collection visibility has changed
    # We need to update collection comments private status
    if "visibility" in after:
        private = collection.visibility == constants.COLLECTION_PRIVATE

        await session.execute(
            update(CollectionComment)
            .filter(CollectionComment.content == collection)
            .values(private=private)
        )

    await session.commit()
    await session.refresh(collection)

    return collection


async def delete_collection(
    session: AsyncSession, collection: Collection, user: User
):
    collection.deleted = True
    session.add(collection)

    # Mark comments for deleted collection as private
    await session.execute(
        update(CollectionComment)
        .filter(CollectionComment.content == collection)
        .values(private=True)
    )

    await create_log(
        session,
        constants.LOG_COLLECTION_DELETE,
        user,
        collection.id,
    )

    await session.commit()

    return True


async def content_compare(
    session: AsyncSession, collection: Collection, args: CollectionArgs
):
    collection_content = await session.scalars(
        select(CollectionContent)
        .filter(CollectionContent.collection == collection)
        .order_by(CollectionContent.order)
    )

    collection_compare = [
        {
            "slug": content.content.slug,
            "comment": content.comment,
            "label": content.label,
            "order": content.order,
        }
        for content in collection_content
    ]

    args_compare = [
        {
            "slug": content.slug,
            "comment": content.comment,
            "label": content.label,
            "order": content.order,
        }
        for content in sorted(args.content, key=lambda content: content.order)
    ]

    return collection_compare == args_compare


async def get_collection_content(
    session: AsyncSession, collection: Collection, slug: str
) -> CollectionContent | None:
    content_model = content_type_to_content_class[collection.content_type]
    return await session.scalar(
        select(CollectionContent)
        .join(content_model, content_model.id == CollectionContent.content_id)
        .filter(
            CollectionContent.collection == collection,
            content_model.slug == slug,
        )
    )


async def lock_collection(session: AsyncSession, collection: Collection):
    await session.scalar(
        select(Collection)
        .filter(Collection.id == collection.id)
        .with_for_update(of=Collection)
        .execution_options(populate_existing=True)
    )


def collection_content_log(entry: CollectionContent):
    return {
        "content_id": str(entry.content_id),
        "content_type": entry.content_type,
        "comment": entry.comment,
        "label": entry.label,
        "order": entry.order,
    }


async def add_collection_content(
    session: AsyncSession,
    collection: Collection,
    content: Anime | Manga | Novel | Character | Person,
    args: CollectionContentAddArgs,
    user: User,
):
    log_data = {}

    if args.label and args.label not in collection.labels_order:
        log_data["old_labels_order"] = collection.labels_order
        collection.labels_order = [*collection.labels_order, args.label]
        log_data["labels_order"] = collection.labels_order

    # New entry goes after the last one with the same label
    group_end = await session.scalar(
        select(func.max(CollectionContent.order)).filter(
            CollectionContent.collection == collection,
            CollectionContent.label == args.label,
        )
    )

    order = (group_end or collection.entries) + 1

    await session.execute(
        update(CollectionContent)
        .filter(
            CollectionContent.collection == collection,
            CollectionContent.order >= order,
        )
        .values(order=CollectionContent.order + 1)
    )

    entry = content_type_to_collection_content_class[collection.content_type](
        content_id=content.id,
        content_type=collection.content_type,
        collection=collection,
        comment=args.comment,
        label=args.label,
        order=order,
    )

    collection.entries += 1
    collection.updated = utcnow()
    session.add_all([collection, entry])

    log_data["added_content"] = collection_content_log(entry)

    await create_log(
        session,
        constants.LOG_COLLECTION_UPDATE,
        user,
        collection.id,
        log_data,
    )

    await session.commit()

    return collection


async def delete_collection_content(
    session: AsyncSession,
    collection: Collection,
    entry: CollectionContent,
    user: User,
):
    log_data = {"deleted_content": collection_content_log(entry)}

    await session.delete(entry)

    await session.execute(
        update(CollectionContent)
        .filter(
            CollectionContent.collection == collection,
            CollectionContent.order > entry.order,
        )
        .values(order=CollectionContent.order - 1)
    )

    if entry.label and not await session.scalar(
        select(func.count(CollectionContent.id)).filter(
            CollectionContent.collection == collection,
            CollectionContent.label == entry.label,
        )
    ):
        log_data["old_labels_order"] = collection.labels_order
        collection.labels_order = [
            label for label in collection.labels_order if label != entry.label
        ]
        log_data["labels_order"] = collection.labels_order

    collection.entries -= 1
    collection.updated = utcnow()
    session.add(collection)

    await create_log(
        session,
        constants.LOG_COLLECTION_UPDATE,
        user,
        collection.id,
        log_data,
    )

    await session.commit()

    return collection


def user_collections_load_options(
    query: Select, content_type: str, slug: str | None
):
    content_model = content_type_to_content_class[content_type]

    entry_filter = [
        CollectionContent.collection_id == Collection.id,
        CollectionContent.content_id
        == select(content_model.id)
        .filter(content_model.slug == slug)
        .scalar_subquery(),
    ]

    # Count instead of exists, so Postgres stays on the collection_id index
    has_content = select(func.count(CollectionContent.id) > 0).filter(
        *entry_filter
    )

    content_label = (
        select(CollectionContent.label).filter(*entry_filter).limit(1)
    )

    # Collection cover is the image of its first entry
    image = (
        select(Image.url)
        .join(content_model, content_model.image_id == Image.id)
        .join(
            CollectionContent,
            CollectionContent.content_id == content_model.id,
        )
        .filter(
            CollectionContent.collection_id == Collection.id,
            CollectionContent.order == 1,
            Image.ignore == False,  # noqa: E712
            Image.uploaded == True,  # noqa: E712
        )
        .limit(1)
        .scalar_subquery()
    )

    return query.options(
        with_expression(Collection.has_content, has_content.scalar_subquery()),
        with_expression(
            Collection.content_label, content_label.scalar_subquery()
        ),
        with_expression(Collection.image, image),
    )


def user_collections_filter(
    query: Select, user: User, args: UserCollectionsArgs
):
    query = query.filter(
        Collection.content_type == args.content_type,
        Collection.deleted == False,  # noqa: E712
        Collection.author == user,
    )

    if args.query:
        query = query.filter(Collection.title.ilike(f"%{args.query}%"))

    return query


async def get_user_collections_count(
    session: AsyncSession, user: User, args: UserCollectionsArgs
) -> int:
    return await session.scalar(
        user_collections_filter(select(func.count(Collection.id)), user, args)
    )


async def get_user_collections(
    session: AsyncSession,
    user: User,
    args: UserCollectionsArgs,
    limit: int,
    offset: int,
) -> ScalarResult[Collection]:
    query = user_collections_load_options(
        user_collections_filter(select(Collection), user, args),
        args.content_type,
        args.content,
    )

    return await session.scalars(
        query.order_by(desc(Collection.created)).limit(limit).offset(offset)
    )


async def get_user_collection_display(
    session: AsyncSession, collection: Collection, slug: str
) -> Collection:
    query = user_collections_load_options(
        select(Collection).filter(Collection.id == collection.id),
        collection.content_type,
        slug,
    )

    return await session.scalar(query.execution_options(populate_existing=True))
