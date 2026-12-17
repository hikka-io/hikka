from app.models import SystemTimestamp, WatchHistory, Digest, Anime
from app.sync.digests.year_summary import generate_year_summary
from app.sync.digests.year_summary import digest_year_summary
from app.common.utils import kyiv_to_utc, utc_to_kyiv
from datetime import datetime
from sqlalchemy import select
from app.utils import utcnow
import helpers


async def test_year_summary_schedule(monkeypatch, test_session):
    years = []

    async def record_year(session, year):
        years.append(year)

    monkeypatch.setattr(
        "app.sync.digests.year_summary.digest.generate_year_summary",
        record_year,
    )

    # Nightly runs at 01:00 Kyiv time
    for kyiv_time in [
        datetime(2026, 11, 30, 1),
        datetime(2026, 12, 1, 1),
        datetime(2026, 12, 31, 1),
        datetime(2027, 1, 1, 1),
        datetime(2027, 1, 2, 1),
        datetime(2027, 2, 1, 1),
        # Missed first night of January still gets final run
        datetime(2028, 1, 3, 1),
        datetime(2028, 1, 4, 1),
    ]:
        monkeypatch.setattr(
            "app.sync.digests.year_summary.digest.utcnow",
            lambda kyiv_time=kyiv_time: kyiv_to_utc(kyiv_time),
        )

        await digest_year_summary()

    assert years == [2026, 2026, 2026, 2027]

    frozen = await test_session.scalars(
        select(SystemTimestamp.name).order_by(SystemTimestamp.name.asc())
    )

    assert list(frozen) == ["year-summary-2026", "year-summary-2027"]


async def test_year_summary_stale_previews(
    aggregator_anime,
    create_test_user,
    create_dummy_user,
    test_session,
):
    year = utc_to_kyiv(utcnow()).year
    user = create_test_user
    dummy = create_dummy_user
    now = utcnow()

    anime = await test_session.scalar(select(Anime).order_by(Anime.slug.asc()))

    test_session.add_all(
        [
            helpers.history_entry(
                WatchHistory,
                user,
                anime,
                datetime(year, 1, 2, 12),
                after={"status": "watching", "episodes": 1},
            ),
            # Preview of user who is no longer reader, last year stays
            Digest(
                name=f"year-summary-{year}",
                user_id=dummy.id,
                data={"version": 2},
                created=now,
                updated=now,
            ),
            Digest(
                name=f"year-summary-{year - 1}",
                user_id=dummy.id,
                data={"version": 2},
                created=now,
                updated=now,
            ),
        ]
    )

    await test_session.commit()

    await generate_year_summary(test_session, year)

    digests = await test_session.execute(
        select(Digest.name, Digest.user_id).order_by(Digest.name.asc())
    )

    assert [(entry.name, entry.user_id) for entry in digests] == [
        (f"year-summary-{year - 1}", dummy.id),
        (f"year-summary-{year}", user.id),
    ]
