from sqlalchemy import select, update
from app.models import Company
from sqlalchemy import func
from app import aggregator
import helpers


async def test_import_companies(test_session, aggregator_companies):
    companies_count = await test_session.scalar(select(func.count(Company.id)))
    assert companies_count == 39

    # Check individual company
    company = await test_session.scalar(
        select(Company).filter(Company.slug == "mappa-360033")
    )

    assert company is not None
    assert company.name == "MAPPA"
    assert company.needs_search_update is True
    assert company.favorites == 25846

    # Indexed company with changed favourites goes back to search
    await test_session.execute(
        update(Company).values(needs_search_update=False)
    )
    await test_session.commit()

    data = await helpers.load_json("tests/data/companies.json")

    for entry in data["list"]:
        if entry["content_id"] == company.content_id:
            entry["favorites"] += 1
            entry["updated"] += 1

    await aggregator.save_companies(test_session, data["list"])

    flagged = await test_session.scalars(
        select(Company.slug).filter(
            Company.needs_search_update == True  # noqa: E712
        )
    )

    assert flagged.all() == ["mappa-360033"]
