from .constants import CONTENT_TYPES, DELETE_TYPES, BATCH_SIZE
from .genres import fetch_genres, fetch_title_genres
from sqlalchemy.ext.asyncio import AsyncSession
from .contributions import fetch_contributions
from .backfill import find_backfill_records
from .favourites import fetch_favourites
from .replay import replay_history
from .titles import fetch_titles
from .summary import summarize
from app.utils import chunkify
from app.models import History
from datetime import datetime
from sqlalchemy import select


class YearStatsGenerator:
    def __init__(self, session: AsyncSession, start: datetime, end: datetime):
        self.session = session
        self.start = start
        self.end = end
        self.stats = {}

    async def calculate(self):
        genres = await fetch_genres(self.session)
        title_genres = await fetch_title_genres(
            self.session, self.start, self.end
        )

        user_ids = await self.fetch_user_ids()

        for batch in chunkify(user_ids, BATCH_SIZE):
            await self.process_batch(batch, genres, title_genres)

        contributions = await fetch_contributions(
            self.session, self.start, self.end
        )

        for user_ref in contributions:
            if user_ref in self.stats:
                self.stats[user_ref].update(contributions[user_ref])

        return self.stats

    # Readers are users with at least one list change in period
    async def fetch_user_ids(self):
        result = await self.session.scalars(
            select(History.user_id)
            .filter(
                History.created >= self.start,
                History.created < self.end,
                History.history_type.in_(list(CONTENT_TYPES)),
            )
            .distinct()
            .order_by(History.user_id)
        )

        return list(result)

    # Plain rows instead of models are released after each batch
    async def fetch_history(self, user_ids):
        result = await self.session.execute(
            select(
                History.id,
                History.user_id,
                History.target_id,
                History.history_type,
                History.created,
                History.data,
            )
            .filter(
                History.user_id.in_(user_ids),
                History.created >= self.start,
                History.created < self.end,
                History.history_type.in_(
                    list(CONTENT_TYPES) + list(DELETE_TYPES)
                ),
            )
            .order_by(History.created.asc(), History.id.asc())
        )

        return list(result)

    async def process_batch(self, user_ids, genres, title_genres):
        history = await self.fetch_history(user_ids)
        titles = await fetch_titles(self.session, history)
        backfill = find_backfill_records(history, titles)

        favourites = await fetch_favourites(
            self.session, user_ids, self.start, self.end
        )

        users = replay_history(history, titles, backfill)

        for user_ref, user in users.items():
            self.stats[user_ref] = summarize(
                user, favourites.get(user_ref, {}), genres, title_genres
            )
