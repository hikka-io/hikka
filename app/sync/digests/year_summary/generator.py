from .franchises import fetch_franchise_parts, completed_franchises
from .backfill import find_backfill_records, find_backfill_days
from .constants import CONTENT_TYPES, DELETE_TYPES, BATCH_SIZE
from .contributions import fetch_contributions, fetch_edits
from .genres import fetch_genres, fetch_title_genres
from sqlalchemy.ext.asyncio import AsyncSession
from app.common.utils import utc_to_kyiv
from .favourites import fetch_favourites
from .scores import fetch_score_changes
from .activity import fetch_log_hours
from app.models import History, User
from .replay import replay_history
from .reviews import fetch_reviews
from .reading import fetch_authors
from .titles import fetch_titles
from .lists import fetch_lists
from .summary import summarize
from app.utils import chunkify
from datetime import datetime
from sqlalchemy import select

from .community import (
    fetch_votes_received,
    fetch_top_comments,
    fetch_votes_given,
    fetch_partners,
    fetch_follows,
)


class YearStatsGenerator:
    def __init__(self, session: AsyncSession, start: datetime, end: datetime):
        self.session = session
        self.start = start
        self.end = end
        self.stats = {}

    async def calculate(self):
        context = {
            "genres": await fetch_genres(self.session),
            "title_genres": await fetch_title_genres(
                self.session, self.start, self.end
            ),
            "year_start": utc_to_kyiv(self.start).date(),
        }

        user_ids = await self.fetch_user_ids()

        for batch in chunkify(user_ids, BATCH_SIZE):
            await self.process_batch(batch, context)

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

    async def fetch_since(self, user_ids):
        result = await self.session.execute(
            select(User.id, User.created).filter(User.id.in_(user_ids))
        )

        return {str(entry.id): entry.created for entry in result}

    async def process_batch(self, user_ids, context):
        history = await self.fetch_history(user_ids)
        titles = await fetch_titles(self.session, history)
        backfill = find_backfill_records(history, titles)
        users = replay_history(history, titles, backfill)

        favourites = await fetch_favourites(
            self.session, user_ids, self.start, self.end
        )

        lists = await fetch_lists(self.session, user_ids)
        since = await self.fetch_since(user_ids)
        authors, persons = await fetch_authors(self.session, titles)
        backfill_days = find_backfill_days(history, backfill)

        log_hours = await fetch_log_hours(
            self.session, user_ids, self.start, self.end
        )

        score_changes = await fetch_score_changes(
            self.session, user_ids, self.start, self.end
        )

        parts = await fetch_franchise_parts(
            self.session, completed_franchises(users)
        )

        comments = await fetch_top_comments(
            self.session, user_ids, self.start, self.end
        )

        votes_received = await fetch_votes_received(
            self.session, user_ids, self.start, self.end
        )

        votes_given = await fetch_votes_given(
            self.session, user_ids, self.start, self.end
        )

        follows = await fetch_follows(
            self.session, user_ids, self.start, self.end
        )

        partners = await fetch_partners(
            self.session, user_ids, self.start, self.end
        )

        edits = await fetch_edits(self.session, user_ids, self.start, self.end)

        reviews = await fetch_reviews(
            self.session, user_ids, self.start, self.end
        )

        batch_context = context | {
            "authors": authors,
            "persons": persons,
            "parts": parts,
        }

        for user_ref, user in users.items():
            user["list"] = lists.get(user_ref, {})
            user["favourites"] = favourites.get(user_ref, {})
            user["log_hours"] = log_hours.get(user_ref, [])
            user["score_changes"] = score_changes.get(user_ref, [])
            user["backfill_days"] = backfill_days.get(user_ref, set())
            user["comment"] = comments.get(user_ref)
            user["votes_received"] = votes_received.get(user_ref, [0] * 12)
            user["votes_given"] = votes_given.get(user_ref, 0)
            user["follows"] = follows.get(user_ref)
            user["partners"] = partners.get(user_ref, [])
            user["edits"] = edits.get(user_ref, [])
            user["reviews"] = reviews.get(user_ref, [])

            stats = summarize(user, batch_context)

            if since.get(user_ref):
                stats["user"] = {"since": since[user_ref]}

            self.stats[user_ref] = stats
