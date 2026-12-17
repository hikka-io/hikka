from .titles import content_models, ids_chunk_size
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, lazyload
from . import constants as summary_constants
from difflib import SequenceMatcher
from sqlalchemy import select, func
from app.utils import chunkify
from datetime import datetime
from app import constants

from app.models import (
    CollectionFavourite,
    Collection,
    Character,
    Article,
    Comment,
    History,
    Person,
    Edit,
)


edit_content_models = content_models | {
    constants.CONTENT_CHARACTER: Character,
    constants.CONTENT_PERSON: Person,
}


def categorize_percentile(percentile: float) -> float:
    if percentile >= 0.999:
        return 0.1
    elif percentile >= 0.99:
        return 1
    elif percentile >= 0.90:
        return 10
    elif percentile >= 0.50:
        return 50
    return None


async def fetch_contributions(
    session: AsyncSession, start: datetime, end: datetime
):
    contributions = {}

    user_ids_subquery = select(History.user_id).filter(
        History.created >= start,
        History.created < end,
        History.history_type.in_(
            [
                constants.HISTORY_WATCH,
                constants.HISTORY_READ_MANGA,
                constants.HISTORY_READ_NOVEL,
            ]
        ),
    )

    comments = await session.execute(
        select(
            Comment.author_id,
            func.count(Comment.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Comment.id))
            .label("percentile"),
        )
        .filter(
            Comment.author_id.in_(user_ids_subquery),
            Comment.created >= start,
            Comment.created < end,
            Comment.private == False,  # noqa: E712
            Comment.deleted == False,  # noqa: E712
            Comment.hidden == False,  # noqa: E712
        )
        .group_by(Comment.author_id)
    )

    for entry in comments:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "comments_count": entry.cnt,
                "comments_percentile": categorize_percentile(entry.percentile),
            }
        )

    articles = await session.execute(
        select(
            Article.author_id,
            func.count(Article.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Article.id))
            .label("percentile"),
        )
        .filter(
            Article.author_id.in_(user_ids_subquery),
            Article.created >= start,
            Article.created < end,
            Article.deleted == False,  # noqa: E712
            Article.draft == False,  # noqa: E712
        )
        .group_by(Article.author_id)
    )

    for entry in articles:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "articles_count": entry.cnt,
                "articles_percentile": categorize_percentile(entry.percentile),
            }
        )

    collections = await session.execute(
        select(
            Collection.author_id,
            func.count(Collection.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Collection.id))
            .label("percentile"),
        )
        .filter(
            Collection.author_id.in_(user_ids_subquery),
            Collection.visibility == constants.COLLECTION_PUBLIC,
            Collection.created >= start,
            Collection.created < end,
            Collection.deleted == False,  # noqa: E712
        )
        .group_by(Collection.author_id)
    )

    for entry in collections:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "collections_count": entry.cnt,
                "collections_percentile": categorize_percentile(
                    entry.percentile
                ),
            }
        )

    edits = await session.execute(
        select(
            Edit.author_id,
            func.count(Edit.id).label("cnt"),
            func.percent_rank()
            .over(order_by=func.count(Edit.id))
            .label("percentile"),
        )
        .filter(
            Edit.author_id.in_(user_ids_subquery),
            Edit.status == constants.EDIT_ACCEPTED,
            Edit.system_edit == False,  # noqa: E712
            Edit.created >= start,
            Edit.created < end,
        )
        .group_by(Edit.author_id)
    )

    for entry in edits:
        contributions.setdefault(str(entry.author_id), {}).update(
            {
                "edits_count": entry.cnt,
                "edits_percentile": categorize_percentile(entry.percentile),
            }
        )

    return contributions


# Edits people wrote in year, system edits are left out
async def fetch_edits(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    result = await session.execute(
        select(
            Edit.content_preview,
            Edit.content_type,
            Edit.content_id,
            Edit.author_id,
            Edit.edit_id,
            Edit.created,
            Edit.status,
            Edit.before,
            Edit.after,
        )
        .filter(
            Edit.author_id.in_(user_ids),
            Edit.system_edit == False,  # noqa: E712
            Edit.hidden == False,  # noqa: E712
            Edit.created >= start,
            Edit.created < end,
        )
        .order_by(Edit.created.asc(), Edit.edit_id.asc())
    )

    edits = {}

    for entry in result:
        edits.setdefault(str(entry.author_id), []).append(entry)

    return edits


def is_description_edit(edit):
    return edit.status == constants.EDIT_ACCEPTED and any(
        field in edit.after for field in summary_constants.DESCRIPTION_FIELDS
    )


# Images of content behind accepted description edits
async def fetch_edit_images(session: AsyncSession, edits):
    ids = {}

    for user_edits in edits.values():
        for edit in user_edits:
            if is_description_edit(edit):
                ids.setdefault(edit.content_type, set()).add(edit.content_id)

    images = {}

    for content_type, content_ids in ids.items():
        model = edit_content_models.get(content_type)

        if model is None:
            continue

        for ids_chunk in chunkify(list(content_ids), ids_chunk_size):
            result = await session.scalars(
                select(model)
                .filter(model.id.in_(ids_chunk))
                .options(lazyload("*"), joinedload(model.image_relation))
            )

            for content in result:
                images[(content_type, str(content.id))] = content.image

    return images


def is_translation(edit):
    before = edit.before or {}

    return any(
        key.endswith(summary_constants.TRANSLATION_SUFFIX)
        and value
        and not before.get(key)
        for key, value in edit.after.items()
    )


# Characters of words that differ between two texts
def changed_characters(before, after):
    old_words = (before or "").split()
    new_words = (after or "").split()
    changed = 0

    matcher = SequenceMatcher(None, old_words, new_words, autojunk=False)

    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag != "equal":
            changed += max(
                sum(len(word) for word in old_words[old_start:old_end]),
                sum(len(word) for word in new_words[new_start:new_end]),
            )

    return changed


# Accepted edit with most characters changed in description
def find_featured_edit(accepted, images):
    featured = None
    featured_changed = 0

    for edit in accepted:
        before = edit.before or {}

        for field in summary_constants.DESCRIPTION_FIELDS:
            if field not in edit.after:
                continue

            changed = changed_characters(before.get(field), edit.after[field])

            if changed < summary_constants.FEATURED_EDIT_MIN_CHANGED:
                continue

            if changed > featured_changed:
                image = images.get((edit.content_type, str(edit.content_id)))
                featured_changed = changed
                featured = {
                    "edit_id": edit.edit_id,
                    "created": edit.created,
                    "content": {"content_type": edit.content_type}
                    | edit.content_preview
                    | {"image": image},
                    "field": field,
                    "before": before.get(field),
                    "after": edit.after[field],
                    "status": edit.status,
                }

    return featured


def summarize_contrib(edits, images):
    if not edits:
        return {}

    accepted = [
        edit for edit in edits if edit.status == constants.EDIT_ACCEPTED
    ]

    contrib = {
        "edits": {
            "total": len(edits),
            "accepted": len(accepted),
            "translations": sum(1 for edit in accepted if is_translation(edit)),
            "pages": len(
                {(edit.content_type, edit.content_id) for edit in edits}
            ),
        }
    }

    if featured := find_featured_edit(accepted, images):
        contrib["featured_edit"] = featured

    return contrib


# Public collections and favourites others gave to collections in year
async def fetch_collections(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    collections = {}

    result = await session.execute(
        select(Collection.author_id, func.count(Collection.id).label("count"))
        .filter(
            Collection.author_id.in_(user_ids),
            Collection.visibility == constants.COLLECTION_PUBLIC,
            Collection.deleted == False,  # noqa: E712
        )
        .group_by(Collection.author_id)
    )

    for entry in result:
        collections[str(entry.author_id)] = {
            "public": entry.count,
            "favourites": 0,
        }

    result = await session.execute(
        select(
            Collection.author_id,
            func.count(CollectionFavourite.id).label("count"),
        )
        .join(Collection, Collection.id == CollectionFavourite.content_id)
        .filter(
            Collection.author_id.in_(user_ids),
            CollectionFavourite.user_id != Collection.author_id,
            CollectionFavourite.deleted == False,  # noqa: E712
            CollectionFavourite.created >= start,
            CollectionFavourite.created < end,
            Collection.deleted == False,  # noqa: E712
        )
        .group_by(Collection.author_id)
    )

    for entry in result:
        collections.setdefault(
            str(entry.author_id), {"public": 0, "favourites": 0}
        )["favourites"] = entry.count

    return collections
