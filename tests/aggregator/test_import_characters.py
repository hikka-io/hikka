from sqlalchemy import select, update
from app.models import Character
from sqlalchemy import func
from app import aggregator
import helpers


async def test_import_characters(test_session, aggregator_characters):
    characters_count = await test_session.scalar(
        select(func.count(Character.id))
    )
    assert characters_count == 419

    # Check individual character
    character = await test_session.scalar(
        select(Character).filter(Character.slug == "edward-elric-3a3963")
    )

    assert character is not None
    assert character.name_en == "Edward Elric"
    assert character.needs_search_update is True
    assert character.favorites == 85959

    # Indexed character with changed favourites goes back to search
    await test_session.execute(
        update(Character).values(needs_search_update=False)
    )
    await test_session.commit()

    data = await helpers.load_json("tests/data/characters.json")

    for entry in data["list"]:
        if entry["content_id"] == character.content_id:
            entry["favorites"] += 1

    await aggregator.save_characters(test_session, data["list"])

    flagged = await test_session.scalars(
        select(Character.slug).filter(
            Character.needs_search_update == True  # noqa: E712
        )
    )

    assert flagged.all() == ["edward-elric-3a3963"]

    # Missing image upstream keeps the one we have
    image_id = character.image_id
    assert image_id is not None

    for entry in data["list"]:
        if entry["content_id"] == character.content_id:
            entry["favorites"] += 1
            entry["image"] = None

    await aggregator.save_characters(test_session, data["list"])
    await test_session.refresh(character)

    assert character.favorites == 85961
    assert character.image_id == image_id


async def test_import_characters_missing_name(
    test_session, aggregator_characters
):
    data = await helpers.load_json("tests/data/characters.json")
    entries = [entry for entry in data["list"] if entry["name_ja"]][:4]
    content_ids = [entry["content_id"] for entry in entries]

    # Missing, empty and edited names, last one is missing upstream as well
    names = [None, "", "Edited name", None]
    entries[3]["name_ja"] = None

    await test_session.execute(
        update(Character).values(needs_search_update=False)
    )

    for content_id, name_ja in zip(content_ids, names):
        await test_session.execute(
            update(Character)
            .filter(Character.content_id == content_id)
            .values(name_ja=name_ja, name_en="Edited name")
        )

    await test_session.commit()

    # Nothing else has changed upstream, updated is the same too
    await aggregator.save_characters(test_session, data["list"])

    test_session.expire_all()

    cache = await test_session.scalars(
        select(Character).filter(Character.content_id.in_(content_ids))
    )

    characters = {entry.content_id: entry for entry in cache}
    result = [characters[content_id] for content_id in content_ids]

    assert [character.name_ja for character in result] == [
        entries[0]["name_ja"],
        entries[1]["name_ja"],
        "Edited name",
        None,
    ]

    # English names are never touched
    assert {character.name_en for character in result} == {"Edited name"}

    # Only filled characters go back to search
    flagged = await test_session.scalars(
        select(Character.content_id).filter(
            Character.needs_search_update == True  # noqa: E712
        )
    )

    assert set(flagged.all()) == set(content_ids[:2])
