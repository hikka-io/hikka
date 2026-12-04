from sqlalchemy import select, update
from app.models import Person
from sqlalchemy import func
from app import aggregator
import helpers


async def test_import_people(test_session, aggregator_people):
    people_count = await test_session.scalar(select(func.count(Person.id)))
    assert people_count == 865

    # Check individual person
    person = await test_session.scalar(
        select(Person).filter(Person.slug == "shinichi-omata-9f95e6")
    )

    assert person is not None
    assert person.name_en == "Shinichi Omata"
    assert person.needs_search_update is True
    assert person.favorites == 235

    # Indexed person with changed favourites goes back to search
    await test_session.execute(update(Person).values(needs_search_update=False))
    await test_session.commit()

    data = await helpers.load_json("tests/data/people.json")

    for entry in data["list"]:
        if entry["content_id"] == person.content_id:
            entry["favorites"] += 1

    await aggregator.save_people(test_session, data["list"])

    flagged = await test_session.scalars(
        select(Person.slug).filter(
            Person.needs_search_update == True  # noqa: E712
        )
    )

    assert flagged.all() == ["shinichi-omata-9f95e6"]

    # Same new person twice in one chunk is saved once
    new_person = {**data["list"][0], "content_id": "new-person"}

    await aggregator.save_people(test_session, [new_person, new_person])

    people_count = await test_session.scalar(select(func.count(Person.id)))
    assert people_count == 866
