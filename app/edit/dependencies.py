from app.common.service.ratelimit import is_rate_limited
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import ValidationError
from sqlalchemy import select
from fastapi import Depends

from .constants import FIRST_CONTENT_APPEARANCE_TO_JOIN_MODEL
from app.utils import check_user_permissions
from app.common.utils import get_sheet_urls
from app.dependencies import auth_required
from app.database import get_session
from datetime import timedelta
from app.errors import Abort
from app import constants
from . import service
from . import utils

from app.service import (
    get_user_by_username,
    get_content_by_slug,
)

from app.models import (
    CharacterEdit,
    Character,
    Person,
    Image,
    Anime,
    Manga,
    Novel,
    Edit,
    User,
)

from .schemas import (
    CharacterSheetLimitsArgs,
    EditContentTypeEnum,
    CharacterEditArgs,
    EditSearchArgs,
    EditArgs,
)


async def validate_edit_search_args(
    args: EditSearchArgs,
    session: AsyncSession = Depends(get_session),
):
    if args.author:
        if not await get_user_by_username(session, args.author):
            raise Abort("edit", "author-not-found")

    if len(args.authors) > 0:
        usernames = {
            username.removeprefix("-").lower() for username in args.authors
        }

        # Excluded authors still have to exist
        valid_authors_count = await service.count_users(
            session, list(usernames)
        )

        if valid_authors_count != len(usernames):
            raise Abort("edit", "author-not-found")

    if args.moderator:
        if not await get_user_by_username(session, args.moderator):
            raise Abort("edit", "moderator-not-found")

    if args.slug:
        if not args.content_type:
            raise Abort("edit", "missing-content-type")

        if not await get_content_by_slug(
            session,
            args.content_type,
            args.slug,
        ):
            raise Abort("edit", "content-not-found")

    return args


async def validate_edit_id(
    edit_id: int,
    session: AsyncSession = Depends(get_session),
) -> Edit:
    """Check whether Edit with edit_id exists"""

    if not (edit := await service.get_edit(session, edit_id)):
        raise Abort("edit", "not-found")

    # Edits of deleted content are hidden
    if edit.hidden or getattr(edit.content, "deleted", False):
        raise Abort("edit", "not-found")

    return edit


async def validate_edit_id_pending(
    edit: Edit = Depends(validate_edit_id),
):
    """Ensure edit has pending status"""

    if edit.status != constants.EDIT_PENDING:
        raise Abort("edit", "not-pending")

    return edit


async def validate_edit_update(
    edit: Edit = Depends(validate_edit_id_pending),
    user: User = Depends(auth_required()),
):
    """Check if user which is trying to update edit it the author
    or moderator"""

    if user != edit.author and not check_user_permissions(
        user, [constants.PERMISSION_EDIT_UPDATE_MODERATOR]
    ):
        raise Abort("permission", "denied")

    return edit


async def validate_edit_close(
    edit: Edit = Depends(validate_edit_id_pending),
    user: User = Depends(
        auth_required(
            permissions=[constants.PERMISSION_EDIT_CLOSE],
            scope=[constants.SCOPE_CLOSE_EDIT],
        )
    ),
):
    """Check if user which is trying to close edit it the author"""

    if user != edit.author:
        raise Abort("edit", "not-author")

    return edit


# Here we make sure that there aren't any invalid keys and that the edits
# are actually different compared to the current version
async def validate_edit_accept(
    edit: Edit = Depends(validate_edit_id_pending),
    session: AsyncSession = Depends(get_session),
) -> Edit:
    """Validate edit right before accepting it"""

    if isinstance(edit.content, Character):
        base, sheet = await service.get_edit_sheets(session, edit.content, edit)
        await validate_character_merge(session, edit.content, base, sheet)

        return edit

    if utils.check_invalid_fields(edit):
        raise Abort("edit", "invalid-field")

    new_after = utils.check_after(edit.after, edit.content)
    if len(new_after) == 0:
        raise Abort("edit", "empty-edit")

    return edit


async def validate_content(
    slug: str,
    content_type: EditContentTypeEnum,
    session: AsyncSession = Depends(get_session),
):
    content = await get_content_by_slug(session, content_type, slug)

    # Deleted titles can't be edited
    if not content or getattr(content, "deleted", False):
        raise Abort("edit", "content-not-found")

    return content


async def validate_edit_create_args(
    content_type: EditContentTypeEnum,
    args: EditArgs,
) -> EditArgs:
    """Validate create edit args"""

    if not utils.check_edit_schema(content_type, args):
        raise Abort("edit", "bad-edit")

    return args


async def validate_character_limits(sheet: dict):
    """Sheet must stay within the character limits"""

    try:
        CharacterSheetLimitsArgs(**sheet)
    except ValidationError:
        raise Abort("edit", "bad-edit")


async def validate_character_merge(
    session: AsyncSession,
    character: Character,
    base: dict,
    sheet: dict,
):
    """Sheet merged into the current one must be within limits and not empty"""

    current, result, _ = await service.get_merged_sheet(
        session, character, base, sheet, lock=True
    )

    # Merged sheet may go over the limits even if each edit didn't
    await validate_character_limits(result)

    _, after = utils.get_changes(current, result)

    if len(after) == 0:
        raise Abort("edit", "empty-edit")


async def validate_character_appearance(
    session: AsyncSession,
    character: Character,
    after: dict,
):
    """First appearance has to be one of the character's titles"""

    for field, (model, link, link_id) in FIRST_CONTENT_APPEARANCE_TO_JOIN_MODEL.items():
        title = after.get(field)

        if title is None:
            continue

        title_id = await session.scalar(
            select(model.id)
            .join(link, link_id == model.id)
            .filter(
                link.character_id == character.id,
                model.deleted == False,                             # noqa: E712
                model.slug == title["slug"],
            )
        )

        if title_id is None:
            raise Abort("edit", "bad-first-title")


def get_relation_slugs(sheet: dict) -> set[str]:
    slugs = set()

    for relation in sheet.get("relations", []):
        slugs.add(relation["slug"])

    return slugs


async def validate_character_relations(
    session: AsyncSession,
    character: Character,
    after: dict,
    base: dict,
):
    """Related characters have to exist and can't be the character that being edited"""

    slugs = get_relation_slugs(after)

    if character.slug in slugs:
        raise Abort("edit", "bad-relation")

    characters = await service.get_characters_by_slugs(session, list(slugs))

    if len(characters) != len(slugs):
        raise Abort("edit", "bad-relation")

    # Relations saved before don't block other changes, only new ones are checked
    new_slugs = slugs - get_relation_slugs(base)

    if len(new_slugs) == 0:
        return

    # Related character has to share a franchise or a title with the character
    allowed_ids = await service.get_franchise_character_ids(
        session, character, list(new_slugs)
    )

    if len(allowed_ids) != len(new_slugs):
        raise Abort("edit", "relation-other-franchise")


async def validate_character_details(session: AsyncSession, after: dict):
    """Titles used in the details have to exist"""

    details = after.get("details", [])
    titles = await service.get_detail_titles(session, details)

    if len(titles) != len(utils.get_content_keys(details)):
        raise Abort("edit", "bad-detail-content")


async def normalize_character_values(values: dict) -> dict:
    try:
        args = CharacterEditArgs(**values)
    except ValidationError:
        raise Abort("edit", "bad-edit")

    # Optional values inside of the fields have to be filled in, so exclude_unset can't be used here
    values = args.model_dump(mode="json", include=args.model_fields_set)

    return values


def validate_character_image(
    image: Image,
    image_type: str,
    character: Character,
    user_ids: list,
    edit: CharacterEdit | None,
):
    """Image has to be uploaded by the authors of the edit"""

    if image.deleted is not None:
        raise Abort("edit", "bad-image-url")

    if utils.is_attached(image, constants.CONTENT_CHARACTER, character.id):
        return

    if image.type != image_type:
        raise Abort("edit", "bad-image-url")

    if image.deletion_request or not image.uploaded:
        raise Abort("edit", "bad-image-url")

    if edit is not None and utils.is_attached(image, constants.CONTENT_SYSTEM_EDIT, edit.id):
        return

    if image.attachment_content_id is not None:
        raise Abort("edit", "bad-image-url")

    if image.user_id not in user_ids:
        raise Abort("edit", "bad-image-url")


async def validate_character_images(
    session: AsyncSession,
    character: Character,
    sheet: dict,
    users: list[User],
    edit: CharacterEdit | None = None,
):
    """Images have to be uploaded by the authors of the edit"""

    urls = utils.get_sheet_image_urls(sheet)
    image_cache = await service.get_image_cache(session, urls)
    user_ids = [user.id for user in users]

    if len(image_cache) != len(urls):
        raise Abort("edit", "bad-image-url")

    # Main image is uploaded with its own type, it is checked first
    # because the type of an image which is already attached is not checked
    main_image_url = sheet["image"]

    if main_image_url is not None:
        main_image = image_cache[main_image_url]

        if main_image.type != constants.UPLOAD_CHARACTER_IMAGE:
            raise Abort("edit", "bad-image-url")

        validate_character_image(
            main_image,
            constants.UPLOAD_CHARACTER_IMAGE,
            character,
            user_ids,
            edit,
        )

    for url in get_sheet_urls(sheet):
        validate_character_image(
            image_cache[url],
            constants.UPLOAD_ATTACHMENT,
            character,
            user_ids,
            edit,
        )


async def validate_character_edit(
    session: AsyncSession,
    character: Character,
    args: EditArgs,
    users: list[User],
    edit: CharacterEdit | None = None,
):
    """Validate proposed changes of the character sheet"""

    args.after = await normalize_character_values(args.after)

    if args.base is not None:
        args.base = await normalize_character_values(args.base)

    stored_base = None

    # Pending edit stores original character's values
    if edit is not None and len(edit.before) > 0:
        stored_base = edit.before

    base, sheet = await service.get_proposal(
        session, character, args.after, args.base, stored_base
    )

    _, after = utils.get_changes(base, sheet)

    if len(after) == 0:
        raise Abort("edit", "empty-edit")

    await validate_character_limits(sheet)
    await validate_character_appearance(session, character, after)
    await validate_character_relations(session, character, after, base)
    await validate_character_details(session, after)
    await validate_character_images(session, character, sheet, users, edit)

    # Auto accepted edit is merged into the current sheet right away
    if args.auto:
        await validate_character_merge(session, character, base, sheet)


async def validate_edit_update_args(
    args: EditArgs,
    edit: Edit = Depends(validate_edit_update),
    author: User = Depends(auth_required()),
    session: AsyncSession = Depends(get_session),
) -> EditArgs:
    """Validate update edit args"""

    if not utils.check_edit_schema(edit.content_type, args):
        raise Abort("edit", "bad-edit")

    if isinstance(edit.content, Character):
        await validate_character_edit(session, edit.content, args, [edit.author, author], edit)
    else:
        args.after = utils.check_after(args.after, edit.content)

    if len(args.after) == 0:
        raise Abort("edit", "empty-edit")

    if args.auto and not check_user_permissions(
        author, [constants.PERMISSION_EDIT_AUTO]
    ):
        raise Abort("permission", "denied")

    return args


async def validate_edit_create(
    content: Anime | Manga | Novel | Character | Person | None = Depends(validate_content),
    args: EditArgs = Depends(validate_edit_create_args),
    author: User = Depends(auth_required()),
    session: AsyncSession = Depends(get_session),
):
    if isinstance(content, Character):
        await validate_character_edit(session, content, args, [author])
    else:
        args.after = utils.check_after(args.after, content)

    if len(args.after) == 0:
        raise Abort("edit", "empty-edit")

    if args.auto and not check_user_permissions(
        author, [constants.PERMISSION_EDIT_AUTO]
    ):
        raise Abort("permission", "denied")

    return args


async def validate_edit_create_rate_limit(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(
        auth_required(
            permissions=[constants.PERMISSION_EDIT_CREATE],
            scope=[constants.SCOPE_CREATE_EDIT],
        )
    ),
):
    if await is_rate_limited(
        session,
        user,
        constants.LOG_EDIT_CREATE,
        limit=25,
        period=timedelta(minutes=5),
        exempt_roles=[constants.ROLE_ADMIN, constants.ROLE_MODERATOR],
    ):
        raise Abort("edit", "rate-limit")

    return user


async def validate_edit_update_rate_limit(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(
        auth_required(
            permissions=[constants.PERMISSION_EDIT_UPDATE],
            scope=[constants.SCOPE_UPDATE_EDIT],
        )
    ),
):
    if await is_rate_limited(
        session,
        user,
        constants.LOG_EDIT_UPDATE,
        limit=25,
        period=timedelta(minutes=5),
        exempt_roles=[constants.ROLE_ADMIN, constants.ROLE_MODERATOR],
    ):
        raise Abort("edit", "rate-limit")

    return user
