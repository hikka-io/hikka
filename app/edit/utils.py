from app.common.utils import get_media_type, get_sheet_urls
from app.models import Edit, Image
from difflib import SequenceMatcher
from pydantic import ValidationError
from app import constants
import json

from .schemas import (
    EditContentTypeEnum,
    CharacterEditArgs,
    PersonEditArgs,
    AnimeEditArgs,
    MangaEditArgs,
    NovelEditArgs,
    EditArgs,
)


def check_edit_schema(
    content_type: EditContentTypeEnum,
    args: EditArgs,
):
    # Make sure we know how to validate proposed content changes
    schemas = {
        constants.CONTENT_CHARACTER: CharacterEditArgs,
        constants.CONTENT_PERSON: PersonEditArgs,
        constants.CONTENT_ANIME: AnimeEditArgs,
        constants.CONTENT_MANGA: MangaEditArgs,
        constants.CONTENT_NOVEL: NovelEditArgs,
    }

    if not (schema := schemas.get(content_type)):
        return False

    # Validate after field with provided schema
    # This check heavily depends on Pydantic's extra="forbid" option
    try:
        schema(**args.after)
    except ValidationError:
        return False

    return True


def check_invalid_fields(edit: Edit):
    """Check if content has unknown fields"""

    for key, _ in edit.after.items():
        if not hasattr(type(edit.content), key):
            return True

    return False


def check_after(after, content):
    """Return only fields which differ from content"""

    # We return new dict since changing edit's after in place
    # wouldn't be saved to database and would only confuse things
    return {
        key: value
        for key, value in after.items()
        if getattr(content, key) != value
    }


def calculate_before(content, after):
    before = {}

    for key, _ in after.items():
        before[key] = getattr(content, key)

    return before

#####################################
### Character sheet: article diff ###
#####################################

# Frontend has the same logic to show changes before they are accepted
# Keep it in sync with features/edit/edit-diff
def clean_node(node):
    """Remove everything what doesn't affect how node looks like"""

    result = {}

    for key, value in node.items():
        if key == "id":
            continue

        if value is None or value is False:
            continue

        if key == "children":
            result[key] = [clean_node(child) for child in value]
            continue

        result[key] = value

    return result


def get_block_key(block: dict) -> str:
    """Return string which is the same for blocks with the same content"""

    return json.dumps(clean_node(block), sort_keys=True, ensure_ascii=False)


def is_empty_paragraph(block: dict) -> bool:
    if block.get("type") != "p":
        return False

    for child in block.get("children", []):
        if child.get("text") != "":
            return False

    return True


def trim_document(document: list[dict] | None) -> list[dict]:
    """Remove empty paragraphs editor adds to the end of the document"""

    result = list(document or [])

    while len(result) > 0 and is_empty_paragraph(result[-1]):
        result.pop()

    return result


def get_opcodes(old: list[dict], new: list[dict]):
    old_keys = [get_block_key(block) for block in old]
    new_keys = [get_block_key(block) for block in new]

    matcher = SequenceMatcher(None, old_keys, new_keys, autojunk=False)

    return matcher.get_opcodes()


def create_row(status: str, base_block: dict | None, block: dict | None):
    return {
        "base_block": base_block,
        "status": status,
        "block": block,
    }


def diff_documents(
    base: list[dict] | None, document: list[dict] | None
) -> list[dict]:
    """Compare two documents block by block"""

    base = trim_document(base)
    document = trim_document(document)
    rows = []

    for tag, i1, i2, j1, j2 in get_opcodes(base, document):
        old_blocks = base[i1:i2]
        new_blocks = document[j1:j2]
        paired = min(len(old_blocks), len(new_blocks))

        status = constants.DIFF_CHANGED

        if tag == "equal":
            status = constants.DIFF_UNCHANGED

        for index in range(paired):
            rows.append(
                create_row(status, old_blocks[index], new_blocks[index])
            )

        for block in old_blocks[paired:]:
            rows.append(create_row(constants.DIFF_REMOVED, block, None))

        for block in new_blocks[paired:]:
            rows.append(create_row(constants.DIFF_ADDED, None, block))

    return rows


def find_insert_position(
    base_index: int,
    positions: dict[int, int],
    current_length: int,
) -> int:
    """Find position after the nearest block which is still present"""

    position = 0

    for index in range(base_index, -1, -1):
        if index in positions:
            position = positions[index] + 1
            break

    # Blocks which were added here by someone else go first
    known_positions = set(positions.values())

    while position < current_length and position not in known_positions:
        position += 1

    return position


def merge_documents(
    rows: list[dict], current: list[dict] | None
) -> list[dict]:
    """Apply changes from the diff rows to the current document"""

    base = []

    for row in rows:
        if row["base_block"] is not None:
            base.append(row["base_block"])

    current = trim_document(current)

    # Find where each base block is located in the current document
    positions = {}

    for _, i1, i2, j1, j2 in get_opcodes(base, current):
        paired = min(i2 - i1, j2 - j1)

        for offset in range(paired):
            positions[i1 + offset] = j1 + offset

    base_keys = set([get_block_key(block) for block in base])
    added_keys = set()

    # Blocks someone else has already added
    for index, block in enumerate(current):
        if index not in positions.values():
            added_keys.add(get_block_key(block))

    replaced = {}
    inserted = {}
    removed = set()
    base_index = -1

    for row in rows:
        if row["base_block"] is not None:
            base_index += 1

        if row["status"] == constants.DIFF_UNCHANGED:
            continue

        if row["status"] == constants.DIFF_REMOVED:
            if base_index in positions:
                removed.add(positions[base_index])

            continue

        is_changed = row["status"] == constants.DIFF_CHANGED

        if is_changed and base_index in positions:
            replaced[positions[base_index]] = row["block"]
            continue

        block_key = get_block_key(row["block"])

        # Block was moved by the author or is completely new
        if block_key in added_keys and block_key not in base_keys:
            continue

        position = find_insert_position(base_index, positions, len(current))
        inserted.setdefault(position, []).append(row["block"])

    result = []

    for index, block in enumerate(current):
        result.extend(inserted.get(index, []))

        if index in removed:
            continue

        result.append(replaced.get(index, block))

    result.extend(inserted.get(len(current), []))

    return result


# Character sheet: merge
def get_order(keys: list, common_keys: set) -> list:
    return [key for key in keys if key in common_keys]


def merge_items(
    base: list[dict],
    draft: list[dict],
    current: list[dict],
    get_key,
) -> list[dict]:
    """Apply changes made between base and draft to the current items"""

    base_items = {get_key(item): item for item in base}
    draft_items = {get_key(item): item for item in draft}
    result = {get_key(item): item for item in current}

    for key in base_items:
        if key not in draft_items:
            result.pop(key, None)

    for key, item in draft_items.items():
        if key not in base_items:
            result[key] = item
            continue

        # Someone else has removed this item and author didn't touch it
        if item == base_items[key]:
            continue

        result[key] = item

    common_keys = set(base_items).intersection(draft_items)
    base_order = get_order(base_items, common_keys)
    draft_order = get_order(draft_items, common_keys)

    if base_order == draft_order:
        return list(result.values())

    # Author has changed the order, so we have to follow it
    ordered_keys = [key for key in draft_items if key in result]
    other_keys = [key for key in result if key not in draft_items]

    return [result[key] for key in ordered_keys + other_keys]


def merge_fields(base: dict, draft: dict, current: dict) -> dict:
    """Keep current value unless it was changed by the author"""

    result = {}

    for key, value in current.items():
        if key in draft and draft[key] != base.get(key):
            value = draft[key]

        result[key] = value

    return result


# Character sheet: external links
def sort_external(external: list[dict]) -> list[dict]:
    """Order of links has no meaning, so it's always the same"""

    return sorted(
        external, key=lambda link: (link["text"].casefold(), link["url"])
    )


# Character sheet: details
def get_content_key(content: dict) -> tuple[str, str]:
    return (content["content_type"], content["slug"])


def get_content_keys(details: list[dict]) -> set[tuple[str, str]]:
    """Return all titles used in the details"""

    keys = set()

    for detail in details:
        # All values of the detail, each may have a title
        entries = [detail, *detail.get("extra_values", [])]

        for entry in entries:
            content = entry.get("content")

            if content is not None:
                keys.add(get_content_key(content))

    return keys


# Character sheet: media
def get_media_values(item: dict, image_cache: dict[str, Image]) -> dict:
    """Return values which depend on the type of media"""

    media_type = get_media_type(item["url"])
    values = {"type": media_type}

    if media_type == constants.MEDIA_IMAGE:
        values["image"] = image_cache[item["url"]]

    else:
        values["external_url"] = item["url"]

    return values


def remove_document_images(elements: list[dict], urls: set[str]):
    """Return copy of the document without specified images"""

    result = []

    for element in elements:
        if element.get("type") == "image" and element.get("url") in urls:
            continue

        if "children" in element:
            children = remove_document_images(element["children"], urls)
            element = {**element, "children": children}

            if element.get("type") == "image_group" and children == []:
                continue

        result.append(element)

    return result


def attach_image(image: Image, content_type: str, content_id):
    image.attachment_content_type = content_type
    image.attachment_content_id = content_id


def attach_images_to_edit(images: list[Image], edit):
    for image in images:
        if image.attachment_content_id is None:
            attach_image(image, constants.CONTENT_SYSTEM_EDIT, edit.id)


def is_attached(image: Image, content_type: str, content_id) -> bool:
    if image.attachment_content_type != content_type:
        return False

    return image.attachment_content_id == content_id


# Character sheet: changes
def get_sheet_image_urls(sheet: dict) -> set[str]:
    """Return urls of uploaded images, the main image included"""

    urls = get_sheet_urls(sheet)

    if sheet["image"] is not None:
        urls.add(sheet["image"])

    return urls


def get_simple_fields(sheet: dict) -> dict:
    return {key: value for key, value in sheet.items() if key not in constants.CHARACTER_SHEET_FIELDS}


def get_document_changes(rows: list[dict]) -> bool:
    for row in rows:
        if row["status"] != constants.DIFF_UNCHANGED:
            return True

    return False


def get_changes(before: dict, after: dict) -> tuple[dict, dict]:
    """Leave only fields which are actually different"""

    changed_before = {}
    changed_after = {}

    for key, value in after.items():
        if key == "article":
            rows = diff_documents(before[key], value)

            if not get_document_changes(rows):
                continue

        elif before[key] == value:
            continue

        changed_before[key] = before[key]
        changed_after[key] = value

    return changed_before, changed_after


def merge_sheets(base: dict, sheet: dict, current: dict) -> dict:
    """Apply changes made between base and sheet to the current sheet"""

    result = merge_fields(
        get_simple_fields(base),
        get_simple_fields(sheet),
        get_simple_fields(current),
    )

    result["details"] = merge_items(
        base["details"],
        sheet["details"],
        current["details"],
        lambda detail: detail["key"].casefold(),
    )

    result["external"] = merge_items(
        base["external"],
        sheet["external"],
        current["external"],
        lambda link: link["url"],
    )

    result["media"] = merge_items(
        base["media"],
        sheet["media"],
        current["media"],
        lambda entry: entry["url"],
    )

    result["relations"] = merge_items(
        base["relations"],
        sheet["relations"],
        current["relations"],
        lambda relation: (relation["slug"], relation["related_role"]),
    )

    result["external"] = sort_external(result["external"])
    result["article"] = current["article"]

    # Changes author has made in the document
    rows = diff_documents(base["article"], sheet["article"])

    if get_document_changes(rows):
        document = current["article"]

        # Description was never converted to the document
        if document is None:
            document = base["article"]

        result["article"] = merge_documents(rows, document) or None

    return result
