from app.edit import utils
from app import constants


def paragraph(text, **values):
    return {"type": "p", "children": [{"text": text}], **values}


def get_statuses(rows):
    return [row["status"] for row in rows]


def create_sheet(**values):
    sheet = {
        "description_ua": None,
        "spoiler_names": [],
        "synonyms": [],
        "name_ja": None,
        "name_en": None,
        "name_ua": None,
        "first_anime_appearance": None,
        "first_manga_appearance": None,
        "first_novel_appearance": None,
        "external": [],
        "details": [],
        "media": [],
        "relations": [],
        "article": None,
    }

    sheet.update(values)

    return sheet


async def test_diff_documents_statuses():
    base = [paragraph("Перший"), paragraph("Другий"), paragraph("Третій")]

    document = [
        paragraph("Перший"),
        paragraph("Другий змінений"),
        paragraph("Новий"),
    ]

    # Third block is replaced, so it's reported as changed
    rows = utils.diff_documents(base, document)

    assert get_statuses(rows) == [
        constants.DIFF_UNCHANGED,
        constants.DIFF_CHANGED,
        constants.DIFF_CHANGED,
    ]

    assert rows[1]["base_block"] == paragraph("Другий")
    assert rows[1]["block"] == paragraph("Другий змінений")


async def test_diff_documents_added_and_removed():
    base = [paragraph("Перший"), paragraph("Другий")]

    rows = utils.diff_documents(base, [paragraph("Другий")])

    assert get_statuses(rows) == [
        constants.DIFF_REMOVED,
        constants.DIFF_UNCHANGED,
    ]

    assert rows[0]["block"] is None

    rows = utils.diff_documents(base, [*base, paragraph("Третій")])

    assert get_statuses(rows) == [
        constants.DIFF_UNCHANGED,
        constants.DIFF_UNCHANGED,
        constants.DIFF_ADDED,
    ]

    assert rows[2]["base_block"] is None

    # Empty document has every block added
    rows = utils.diff_documents(None, base)

    assert get_statuses(rows) == [constants.DIFF_ADDED, constants.DIFF_ADDED]


async def test_diff_documents_ignores_editor_values():
    base = [paragraph("Перший")]

    # Editor adds ids, empty marks and empty paragraphs to the end
    document = [
        {
            "id": "abc",
            "type": "p",
            "children": [{"text": "Перший", "bold": False}],
        },
        paragraph(""),
        paragraph(""),
    ]

    rows = utils.diff_documents(base, document)

    assert get_statuses(rows) == [constants.DIFF_UNCHANGED]


async def test_diff_documents_formatting_is_change():
    base = [paragraph("Перший")]
    document = [{"type": "p", "children": [{"text": "Перший", "bold": True}]}]

    rows = utils.diff_documents(base, document)

    assert get_statuses(rows) == [constants.DIFF_CHANGED]


async def test_merge_documents_without_changes_elsewhere():
    base = [paragraph("А"), paragraph("Б")]
    document = [paragraph("А"), paragraph("Б змінений")]

    rows = utils.diff_documents(base, document)

    # Current document is the same as base
    assert utils.merge_documents(rows, base) == document


async def test_merge_documents_keeps_other_changes():
    base = [paragraph("А"), paragraph("Б"), paragraph("В")]
    current = [paragraph("А змінений"), paragraph("Б"), paragraph("В")]
    document = [paragraph("А"), paragraph("Б"), paragraph("В змінений")]

    rows = utils.diff_documents(base, document)

    assert utils.merge_documents(rows, current) == [
        paragraph("А змінений"),
        paragraph("Б"),
        paragraph("В змінений"),
    ]


async def test_merge_documents_remove_block():
    base = [paragraph("А"), paragraph("Б"), paragraph("В")]
    current = [paragraph("Новий"), *base]

    rows = utils.diff_documents(base, [paragraph("А"), paragraph("В")])

    assert utils.merge_documents(rows, current) == [
        paragraph("Новий"),
        paragraph("А"),
        paragraph("В"),
    ]


async def test_merge_documents_block_already_removed():
    base = [paragraph("А"), paragraph("Б")]
    current = [paragraph("А")]

    # Author changes block someone else has removed
    rows = utils.diff_documents(base, [paragraph("А"), paragraph("Б2")])

    # Changed block is inserted at the nearest position
    assert utils.merge_documents(rows, current) == [
        paragraph("А"),
        paragraph("Б2"),
    ]


async def test_merge_documents_add_same_place():
    base = [paragraph("А"), paragraph("Б")]
    current = [paragraph("А"), paragraph("Інший"), paragraph("Б")]

    rows = utils.diff_documents(
        base, [paragraph("А"), paragraph("Мій"), paragraph("Б")]
    )

    # Block added earlier stays first
    assert utils.merge_documents(rows, current) == [
        paragraph("А"),
        paragraph("Інший"),
        paragraph("Мій"),
        paragraph("Б"),
    ]


async def test_merge_documents_add_to_start():
    base = [paragraph("А")]

    rows = utils.diff_documents(base, [paragraph("Початок"), paragraph("А")])

    assert utils.merge_documents(rows, base) == [
        paragraph("Початок"),
        paragraph("А"),
    ]


async def test_merge_documents_block_already_added():
    base = [paragraph("А")]
    current = [paragraph("А"), paragraph("Новий")]

    # Two authors add the same block
    rows = utils.diff_documents(base, [paragraph("А"), paragraph("Новий")])

    # It isn't duplicated
    assert utils.merge_documents(rows, current) == current


async def test_merge_items():
    def get_key(item):
        return item["key"]

    base = [{"key": "a", "value": 1}, {"key": "b", "value": 1}]
    current = [{"key": "a", "value": 2}, {"key": "c", "value": 1}]

    # Author changes "b", leaves "a" as is and adds "d"
    draft = [
        {"key": "a", "value": 1},
        {"key": "b", "value": 3},
        {"key": "d", "value": 1},
    ]

    result = utils.merge_items(base, draft, current, get_key)

    # Value of "a" changed by someone else is kept, "b" is added back
    assert result == [
        {"key": "a", "value": 2},
        {"key": "c", "value": 1},
        {"key": "b", "value": 3},
        {"key": "d", "value": 1},
    ]


async def test_merge_items_removed_by_other():
    def get_key(item):
        return item["key"]

    base = [{"key": "a"}, {"key": "b"}]
    current = [{"key": "b"}]
    draft = [{"key": "a"}, {"key": "b"}, {"key": "c"}]

    # Author didn't touch "a", so it stays removed
    result = utils.merge_items(base, draft, current, get_key)

    assert result == [{"key": "b"}, {"key": "c"}]


async def test_merge_items_removed_by_author():
    def get_key(item):
        return item["key"]

    base = [{"key": "a"}, {"key": "b"}]
    current = [{"key": "a"}, {"key": "b"}, {"key": "c"}]

    result = utils.merge_items(base, [{"key": "b"}], current, get_key)

    assert result == [{"key": "b"}, {"key": "c"}]


async def test_merge_items_order():
    def get_key(item):
        return item["key"]

    base = [{"key": "a"}, {"key": "b"}]
    current = [{"key": "a"}, {"key": "c"}, {"key": "b"}]
    draft = [{"key": "b"}, {"key": "a"}]

    # Author's order is followed, other items go to the end
    result = utils.merge_items(base, draft, current, get_key)

    assert result == [{"key": "b"}, {"key": "a"}, {"key": "c"}]


async def test_merge_fields():
    base = {"name_ua": None, "name_en": "Al", "synonyms": []}
    current = {"name_ua": "Альфонс", "name_en": "Alphonse", "synonyms": []}
    draft = {"name_ua": None, "name_en": "Al", "synonyms": ["Ал"]}

    # Only fields changed by the author replace the current ones
    assert utils.merge_fields(base, draft, current) == {
        "name_ua": "Альфонс",
        "name_en": "Alphonse",
        "synonyms": ["Ал"],
    }


async def test_get_changes():
    before = create_sheet(article=[paragraph("А")])

    after = create_sheet(
        name_ua="Альфонс",
        article=[paragraph("А", id="abc"), paragraph("")],
    )

    # Document with the same blocks isn't a change
    changed_before, changed_after = utils.get_changes(before, after)

    assert changed_before == {"name_ua": None}
    assert changed_after == {"name_ua": "Альфонс"}


async def test_sort_external():
    external = [
        {"text": "wiki", "url": "https://b.example.com/"},
        {"text": "Wiki", "url": "https://a.example.com/"},
        {"text": "Forum", "url": "https://c.example.com/"},
    ]

    assert utils.sort_external(external) == [
        {"text": "Forum", "url": "https://c.example.com/"},
        {"text": "Wiki", "url": "https://a.example.com/"},
        {"text": "wiki", "url": "https://b.example.com/"},
    ]


async def test_get_content_keys():
    details = [
        {
            "key": "Вік",
            "value": "14",
            "content": {"content_type": "anime", "slug": "fma"},
            "extra_values": [
                {
                    "value": "15",
                    "content": {"content_type": "manga", "slug": "fma"},
                },
                {"value": "16", "url": "https://example.com/"},
            ],
        },
        {"key": "Зріст", "value": "140"},
    ]

    assert utils.get_content_keys(details) == {
        ("anime", "fma"),
        ("manga", "fma"),
    }


async def test_merge_sheets():
    video = {
        "title": "Трейлер",
        "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "spoiler": False,
    }

    base = create_sheet(external=[], media=[])
    current = create_sheet(
        name_ua="Альфонс",
        external=[{"text": "Wiki", "url": "https://b.example.com/"}],
    )

    sheet = create_sheet(
        external=[{"text": "Forum", "url": "https://a.example.com/"}],
        media=[video],
        article=[paragraph("Опис")],
    )

    result = utils.merge_sheets(base, sheet, current)

    assert result["name_ua"] == "Альфонс"
    assert result["media"] == [video]
    assert result["article"] == [paragraph("Опис")]

    # Links are sorted after the merge
    assert result["external"] == [
        {"text": "Forum", "url": "https://a.example.com/"},
        {"text": "Wiki", "url": "https://b.example.com/"},
    ]


async def test_merge_sheets_legacy_document():
    legacy = [paragraph("Молодший брат")]

    # Character has no document yet, base comes from the form
    base = create_sheet(article=legacy)
    current = create_sheet(description_ua="Молодший брат")
    sheet = create_sheet(article=[*legacy, paragraph("Новий")])

    result = utils.merge_sheets(base, sheet, current)

    assert result["description_ua"] == "Молодший брат"
    assert result["article"] == [*legacy, paragraph("Новий")]


async def test_merge_sheets_remove_document():
    base = create_sheet(article=[paragraph("А")])
    current = create_sheet(article=[paragraph("А")])

    # Document without blocks is stored as empty
    result = utils.merge_sheets(base, create_sheet(article=None), current)

    assert result["article"] is None
