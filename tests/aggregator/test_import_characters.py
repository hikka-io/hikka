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
