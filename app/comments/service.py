from sqlalchemy import ScalarResult, or_, select, desc, asc, func, update
from app.common.schemas.comments import CommentContentTypeEnum
from app.common.service.sort import build_comments_order_by
from sqlalchemy.orm.attributes import set_committed_value
from app.common.schemas.reviews import ReviewRecommended
from app.common.service.score import get_user_list_score
from app.common.service.reviews import get_review_stats
from app.common.schemas.reviews import ReviewArgs
from .schemas import CommentableType, CommentType
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import with_expression
from sqlalchemy.orm import immediateload
from sqlalchemy.orm import selectinload
from sqlalchemy.orm import joinedload
from collections import defaultdict
from sqlalchemy_utils import Ltree
from sqlalchemy.orm import aliased
from .utils import uuid_to_path
from datetime import datetime
from app.utils import utcnow
from uuid import UUID, uuid4
from app import constants
from app import utils
import copy

from app.service import (
    get_my_score_subquery,
    get_content_by_id,
    insert_or_skip,
    create_log,
)

from app.models import (
    CollectionContent,
    CollectionComment,
    CharacterComment,
    ContainerComment,
    ArticleComment,
    PersonComment,
    CharacterEdit,
    AnimeComment,
    MangaComment,
    NovelComment,
    EditComment,
    Collection,
    PersonEdit,
    AnimeEdit,
    MangaEdit,
    NovelEdit,
    Character,
    Comment,
    Digest,
    Review,
    Person,
    Anime,
    Manga,
    Novel,
    User,
    Edit,
)


content_type_to_comment_class: dict[str, type[Comment]] = {
    constants.CONTENT_COLLECTION: CollectionComment,
    constants.CONTENT_CHARACTER: CharacterComment,
    constants.CONTENT_CONTAINER: ContainerComment,
    constants.CONTENT_SYSTEM_EDIT: EditComment,
    constants.CONTENT_ARTICLE: ArticleComment,
    constants.CONTENT_PERSON: PersonComment,
    constants.CONTENT_ANIME: AnimeComment,
    constants.CONTENT_MANGA: MangaComment,
    constants.CONTENT_NOVEL: NovelComment,
}


async def update_thread_replies_count(session: AsyncSession, comment: Comment):
    # Replies count includes whole thread below comment so after reply
    # is written or hidden we recount it for every comment above it
    descendant = aliased(Comment)

    await session.execute(
        update(Comment)
        .filter(
            Comment.path.ancestor_of(comment.path),
            Comment.id != comment.id,
        )
        .values(
            total_replies=select(func.count(descendant.id))
            .filter(
                descendant.path.descendant_of(Comment.path),
                descendant.deleted == False,  # noqa: E712
                descendant.hidden == False,  # noqa: E712
                descendant.id != Comment.id,
            )
            .scalar_subquery()
        )
    )


async def get_comment(
    session: AsyncSession,
    comment_reference: UUID,
    request_user: User | None = None,
) -> Comment:
    return await session.scalar(
        select(Comment)
        .filter(
            Comment.id == comment_reference,
            Comment.deleted == False,  # noqa: E712
        )
        .options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            )
        )
    )


async def get_comments_count(
    session: AsyncSession,
    content_type: CommentContentTypeEnum,
    content: CommentableType,
    first_level_only: bool = False,
):
    query = select(
        func.count(Comment.id).filter(
            Comment.hidden == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
            Comment.content_type == content_type,
            Comment.content_id == content.id,
        )
    )

    if first_level_only:
        query = query.filter(func.nlevel(Comment.path) == 1)

    return await session.scalar(query)


async def insert_review(
    session: AsyncSession,
    comment: Comment,
    recommended: str,
    created: datetime,
    updated: datetime,
) -> Review | None:
    """Write review for comment unless its author already has one"""

    # Review references comment so comment has to be written first
    await session.flush()

    score = await get_user_list_score(
        session, comment.content_type, comment.content_id, comment.author
    )

    # Parallel requests may get here at the same time
    # so unique index decides which one writes the review
    review = await insert_or_skip(
        session,
        Review,
        [Review.content_type, Review.content_id, Review.author_id],
        {
            "content_type": comment.content_type,
            "content_id": comment.content_id,
            "author_id": comment.author_id,
            "comment_id": comment.id,
            "recommended": recommended,
            "created": created,
            "updated": updated,
            "score": score,
        },
    )

    if review:
        set_committed_value(comment, "review", review)

    return review


async def create_comment(
    session: AsyncSession,
    content_type: CommentContentTypeEnum,
    content: CommentableType,
    author: User,
    text: str,
    comment_review: None | ReviewArgs = None,
    parent: Comment | None = None,
):
    comment_model = content_type_to_comment_class[content_type]
    now = utcnow()

    comment = comment_model(
        **{
            "content_type": content_type,
            "content_id": content.id,
            "text": text,
            "private": False,
            "author": author,
            "vote_score": 0,
            "created": now,
            "updated": now,
            "id": uuid4(),
            "score": 0,
        }
    )

    # Here we handle comments for private collections
    if content_type == constants.CONTENT_COLLECTION:
        visibility = await session.scalar(
            select(Collection.visibility).filter(Collection.id == content.id)
        )

        if visibility == constants.COLLECTION_PRIVATE:
            comment.private = True

    # Only comments of public year summaries get to feed
    if (
        content_type == constants.CONTENT_CONTAINER
        and content.container_type == constants.CONTAINER_YEAR_SUMMARY
    ):
        public_digest = await session.scalar(
            select(Digest.id).filter(
                Digest.private == False,  # noqa: E712
                Digest.user_id == content.user_id,
                Digest.name == content.name,
            )
        )

        comment.private = public_digest is None

    ltree_id = Ltree(uuid_to_path(comment.id))
    comment.path = ltree_id if parent is None else parent.path + ltree_id

    session.add(comment)

    if comment_review is not None and not await insert_review(
        session, comment, comment_review.recommended, now, now
    ):
        # Parallel request has written review for this content first
        await session.rollback()
        return None

    await session.flush()

    # Update replies count for whole thread after new comment is written
    if parent:
        await update_thread_replies_count(session, comment)

    # Update comments count here
    content.comments_count = await get_comments_count(
        session, content_type, content
    )

    content.comments_count_pagination = await get_comments_count(
        session, content_type, content, True
    )

    # Update review stats here
    if comment_review is not None:
        content.review_stats = await get_review_stats(
            session, content_type, content.id
        )

    log_data = {"content_type": comment.content_type}
    if comment_review is not None:
        log_data["recommended"] = comment_review.recommended

    await create_log(
        session,
        constants.LOG_COMMENT_WRITE,
        author,
        comment.id,
        log_data,
    )

    await session.commit()

    return comment


async def get_comment_by_content(
    session: AsyncSession,
    content_type: CommentContentTypeEnum,
    content_id: str,
    reference: str,
) -> Comment | None:
    return await session.scalar(
        select(Comment).filter(
            Comment.deleted == False,  # noqa: E712
            Comment.content_type == content_type,
            Comment.content_id == content_id,
            Comment.id == reference,
        )
    )


def filter_comments_review(
    query,
    comment_type: CommentType,
    recommended: ReviewRecommended | None,
):
    # Here we filter for reviews
    # or if specific review recommendation filter is set
    if comment_type == "review" or recommended is not None:
        review_filter_args = []

        if recommended is not None:
            review_filter_args.append((Review.recommended == recommended))

        query = query.filter(Comment.review.has(*review_filter_args))

    # Or only show comments
    elif comment_type == "comment":
        query = query.filter(~Comment.review.has())

    return query


async def get_comments_count_by_content_id(
    session: AsyncSession,
    content_id: str,
    comment_type: CommentType,
    recommended: ReviewRecommended | None,
) -> int:
    """Count comments for given content"""

    query = select(
        func.count(Comment.id).filter(
            Comment.deleted == False,  # noqa: E712
            Comment.content_id == content_id,
            func.nlevel(Comment.path) == 1,
            or_(
                Comment.hidden == False,  # noqa: E712
                Comment.total_replies > 0,
            ),
        )
    )

    query = filter_comments_review(query, comment_type, recommended)

    return await session.scalar(query)


async def get_comments_count_by_thread(
    session: AsyncSession,
    base_comment: Comment,
) -> int:
    """Count comments in given thread"""

    return await session.scalar(
        select(func.count(Comment.id)).filter(
            Comment.deleted == False,  # noqa: E712
            Comment.path.descendant_of(base_comment.path),
            or_(
                Comment.hidden == False,  # noqa: E712,
                Comment.total_replies > 0,
            ),
        )
    )


async def get_comments_by_thread(
    session: AsyncSession,
    base_comment: Comment,
    request_user: User | None,
    limit: int,
    offset: int,
) -> ScalarResult[Comment]:
    query = select(Comment).filter(
        Comment.deleted == False,  # noqa: E712
        Comment.path.descendant_of(base_comment.path),
        or_(
            Comment.hidden == False,  # noqa: E712,
            Comment.total_replies > 0,
        ),
    )

    return await session.scalars(
        query.options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            ),
            selectinload(Comment.review),
        )
        .order_by(Comment.created.asc())
        .limit(limit)
        .offset(offset)
    )


async def get_comments_by_content_id(
    session: AsyncSession,
    content_id: str,
    request_user: User | None,
    comment_type: CommentType,
    recommended: ReviewRecommended | None,
    sort: str,
    limit: int,
    offset: int,
) -> ScalarResult[Comment]:
    """Return comments for given content"""

    query = select(Comment).filter(
        func.nlevel(Comment.path) == 1,
        Comment.content_id == content_id,
        Comment.deleted == False,  # noqa: E712
        or_(
            Comment.hidden == False,  # noqa: E712,
            Comment.total_replies > 0,
        ),
    )

    query = filter_comments_review(query, comment_type, recommended)

    return await session.scalars(
        query.options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            ),
            selectinload(Comment.review),
        )
        .order_by(*build_comments_order_by(sort))
        .limit(limit)
        .offset(offset)
    )


async def get_comments_count_by_user(
    session: AsyncSession,
    user: User,
    comment_type: CommentType,
    recommended: ReviewRecommended | None,
    first_level_only: bool = False,
) -> int:
    query = select(
        func.count(Comment.id).filter(
            Comment.hidden == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
            Comment.private == False,  # noqa: E712
            Comment.author == user,
        )
    )

    if first_level_only:
        query = query.filter(func.nlevel(Comment.path) == 1)

    query = filter_comments_review(query, comment_type, recommended)

    return await session.scalar(query)


async def get_comments_by_user(
    session: AsyncSession,
    user: User,
    request_user: User | None,
    comment_type: CommentType,
    recommended: ReviewRecommended | None,
    sort: str,
    limit: int,
    offset: int,
    first_level_only: bool = False,
) -> ScalarResult[Comment]:
    query = select(Comment).filter(
        Comment.author == user,
        Comment.deleted == False,  # noqa: E712
        Comment.hidden == False,  # noqa: E712,
        Comment.private == False,  # noqa: E712
    )

    if first_level_only:
        query = query.filter(func.nlevel(Comment.path) == 1)

    query = filter_comments_review(query, comment_type, recommended)

    return await session.scalars(
        query.options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            ),
            selectinload(Comment.review),
        )
        .order_by(*build_comments_order_by(sort))
        .limit(limit)
        .offset(offset)
    )


async def get_sub_comments(
    session: AsyncSession,
    base_comment: Comment,
    request_user: User | None,
):
    return await session.scalars(
        select(Comment)
        .filter(
            Comment.deleted == False,  # noqa: E712
            Comment.path.descendant_of(base_comment.path),
            Comment.id != base_comment.id,
            or_(
                Comment.hidden == False,  # noqa: E712,
                Comment.total_replies > 0,
            ),
        )
        .options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            )
        )
        .order_by(Comment.created.asc())
        # .limit(10)  # TODO: enable after deprecating non flat comments
    )


async def get_sub_comments_by_threads(
    session: AsyncSession,
    base_comments: list[Comment],
    request_user: User | None,
    limit: int | None = None,
) -> dict[str, list[Comment]]:
    """Return replies of top level comments grouped by thread"""

    if not base_comments:
        return {}

    filters = [
        Comment.deleted == False,  # noqa: E712
        or_(*[Comment.path.descendant_of(base.path) for base in base_comments]),
        Comment.id.not_in([base.id for base in base_comments]),
        or_(
            Comment.hidden == False,  # noqa: E712,
            Comment.total_replies > 0,
        ),
    ]

    query = select(Comment).filter(*filters)

    # Number replies inside each thread to take first ones in single query
    if limit is not None:
        ranked = (
            select(
                Comment.id,
                func.row_number()
                .over(
                    partition_by=func.subpath(Comment.path, 0, 1),
                    order_by=Comment.created.asc(),
                )
                .label("position"),
            )
            .filter(*filters)
            .subquery()
        )

        query = (
            select(Comment)
            .join(ranked, ranked.c.id == Comment.id)
            .filter(ranked.c.position <= limit)
        )

    comments = await session.scalars(
        query.options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            )
        ).order_by(Comment.created.asc())
    )

    threads = defaultdict(list)

    for comment in comments:
        threads[str(comment.path).split(".")[0]].append(comment)

    return threads


async def edit_comment(
    session: AsyncSession,
    comment: Comment,
    text: str,
    comment_review: Review | None = None,
) -> Comment | None:
    now = utcnow()

    old_text = comment.text
    comment.updated = now
    comment.text = text
    new_text = comment.text

    # SQLAlchemy quirks
    comment.history = copy.deepcopy(comment.history)
    comment.history.append(
        {
            "updated": utils.to_timestamp(now),
            "text": old_text,
        }
    )

    review_before = None
    review_after = None

    if review := await session.scalar(
        select(Review).filter(Review.comment == comment)
    ):
        review_before = {"recommended": review.recommended}

        if comment_review is None:
            await session.delete(review)

        else:
            # Mark review as updated if value has changed
            if review.recommended != comment_review.recommended:
                review.updated = now

            review.recommended = comment_review.recommended
            review_after = {"recommended": review.recommended}

    else:
        if comment_review is not None:
            if not (
                review := await insert_review(
                    session,
                    comment,
                    comment_review.recommended,
                    comment.created,
                    comment.updated,
                )
            ):
                # Parallel request has written review for this content first
                await session.rollback()
                return None

            review_after = {"recommended": review.recommended}

    await session.flush()

    # Update review stats here if review was added, changed or removed
    if review_before is not None or review_after is not None:
        content = await get_content_by_id(
            session, comment.content_type, comment.content_id
        )

        content.review_stats = await get_review_stats(
            session, comment.content_type, comment.content_id
        )

    log_data = {
        "content_type": comment.content_type,
        "old_text": old_text,
        "new_text": new_text,
    }

    if review_before is not None or review_after is not None:
        log_data["review_before"] = review_before
        log_data["review_after"] = review_after

    await create_log(
        session,
        constants.LOG_COMMENT_EDIT,
        comment.author,
        comment.id,
        data=log_data,
    )

    await session.commit()

    return comment


async def hide_comment(session: AsyncSession, comment: Comment, user: User):
    comment.updated = utcnow()
    comment.hidden_by = user
    comment.hidden = True

    await session.flush()

    # Update comments count here
    content = await get_content_by_id(
        session, comment.content_type, comment.content_id
    )

    content.comments_count = await get_comments_count(
        session, comment.content_type, content
    )

    content.comments_count_pagination = await get_comments_count(
        session, comment.content_type, content, True
    )

    # If comment has review we delete it
    # Not sure if thats the best approach but it's simple one
    if len(comment.path) == 1:
        if review := await session.scalar(
            select(Review).filter(Review.comment == comment)
        ):
            await session.delete(review)

            content.review_stats = await get_review_stats(
                session, comment.content_type, comment.content_id
            )

    else:
        await update_thread_replies_count(session, comment)

    await create_log(
        session,
        constants.LOG_COMMENT_HIDE,
        user,
        comment.id,
        {"content_type": comment.content_type},
    )

    await session.commit()

    return True


# NOTE: I still hate this function but less than before.
# NOTE: This code is a liability. It must be updated when
# new identities added for Comment or Edit
# TODO: Why the hell this even exists?
async def generate_preview(
    session: AsyncSession,
    original_comment: Comment,
):
    comment = await session.scalar(
        select(Comment)
        .filter(Comment.id == original_comment.id)
        .options(
            immediateload(CollectionComment.content),
            immediateload(CharacterComment.content),
            immediateload(ContainerComment.content),
            immediateload(ArticleComment.content),
            immediateload(PersonComment.content),
            immediateload(AnimeComment.content),
            immediateload(MangaComment.content),
            immediateload(NovelComment.content),
            immediateload(EditComment.content),
            selectinload(Comment.review),
        )
        .order_by(desc(Comment.created))
    )

    title = None
    slug = comment.content.slug
    image = None

    if isinstance(comment, AnimeComment):
        image = comment.content.image
        title = (
            comment.content.title_ua
            or comment.content.title_en
            or comment.content.title_ja
        )

    if isinstance(comment, PersonComment):
        image = comment.content.image
        title = (
            comment.content.name_ua
            or comment.content.name_en
            or comment.content.name_native
        )

    if isinstance(comment, CharacterComment):
        image = comment.content.image
        title = (
            comment.content.name_ua
            or comment.content.name_en
            or comment.content.name_ja
        )

    if isinstance(comment, MangaComment) or isinstance(comment, NovelComment):
        image = comment.content.image
        title = (
            comment.content.title_ua
            or comment.content.title_en
            or comment.content.title_original
        )

    if isinstance(comment, ArticleComment):
        title = comment.content.title

    if isinstance(comment, ContainerComment):
        title = comment.content.title

    if isinstance(comment, EditComment):
        # This is horrible hack, but we need this to prevent SQLAlchemy bug
        # For some reason edit content is not loaded sometimes
        await session.refresh(comment.content)

        edit = await session.scalar(
            select(Edit)
            .filter(Edit.id == comment.content_id)
            .options(
                joinedload(AnimeEdit.content).joinedload(Anime.image_relation),
                joinedload(MangaEdit.content).joinedload(Manga.image_relation),
                joinedload(NovelEdit.content).joinedload(Novel.image_relation),
                joinedload(CharacterEdit.content).joinedload(
                    Character.image_relation
                ),
                joinedload(PersonEdit.content).joinedload(
                    Person.image_relation
                ),
            )
        )

        if edit:
            image = (
                edit.content.image
                if isinstance(comment.content.content, Anime)
                else edit.content.image
            )

    if isinstance(comment, CollectionComment):
        collection_content = await session.scalar(
            select(CollectionContent)
            .filter(CollectionContent.collection == comment.content)
            .order_by(asc(CollectionContent.order))
            .limit(1)
        )

        content = collection_content.content

        image = (
            content.image
            if comment.content.content_type == constants.CONTENT_ANIME
            else content.image
        )

        title = collection_content.collection.title

    preview = {
        "title": title,
        "image": image,
        "slug": slug,
    }

    # Tells which page comments of this container belong to
    if isinstance(comment, ContainerComment):
        preview["container_type"] = comment.content.container_type
        preview["container_data"] = comment.content.data

    original_comment.preview = preview

    session.add(original_comment)
    await session.commit()

    return original_comment


# DEPRECATED
async def latest_comments(session: AsyncSession):
    comments = await session.scalars(
        select(Comment)
        .filter(
            func.nlevel(Comment.path) == 1,
            Comment.hidden == False,  # noqa: E712
            Comment.private == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
        )
        .order_by(desc(Comment.created))
        .limit(3)
    )

    return comments


# DEPRECATED
async def count_comments(
    session: AsyncSession,
) -> int:
    """Count comments"""

    return await session.scalar(
        select(func.count(Comment.id)).filter(
            func.nlevel(Comment.path) == 1,
            Comment.hidden == False,  # noqa: E712
            Comment.private == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
        )
    )


# DEPRECATED
async def get_comments(
    session: AsyncSession,
    request_user: User | None,
    limit: int,
    offset: int,
):
    query = select(Comment).filter(
        func.nlevel(Comment.path) == 1,
        Comment.private == False,  # noqa: E712
        Comment.deleted == False,  # noqa: E712
        Comment.hidden == False,  # noqa: E712
    )

    return await session.scalars(
        query.options(
            with_expression(
                Comment.my_score,
                get_my_score_subquery(
                    Comment, constants.CONTENT_COMMENT, request_user
                ),
            ),
            selectinload(Comment.review),
        )
        .order_by(desc(Comment.created))
        .limit(limit)
        .offset(offset)
    )
