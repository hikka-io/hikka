from .genres import fetch_genres, fetch_title_genres, find_top_genres
from app.sync.digests.utils import find_consecutive_days
from app.common.utils import utc_to_kyiv, get_month
from sqlalchemy.ext.asyncio import AsyncSession
from .contributions import fetch_contributions
from app.utils import round_datetime
from app.models import History
from datetime import datetime
from sqlalchemy import select
from app import constants
import copy

from .constants import (
    MONTHLY_DISPLAY_LIMIT,
    DEFAULT_WATCH_ENTRY,
    DEFAULT_READ_ENTRY,
    TRACKED_STATUSES,
    SUMMARY_VERSION,
    COMPLETED,
    TOP_LIMIT,
    PLANNED,
    MONTHS,
)


class YearStatsGenerator:
    def __init__(self, session: AsyncSession, start: datetime, end: datetime):
        self.session = session
        self.history = []

        # Start/end range for building stats
        self.start = start
        self.end = end

        # Here we hold bunch of temporary stuff
        self.activity_days = {}
        self.status_cache = {}
        self.state_cache = {}

        # Final result
        self.stats = {}

    async def calculate(self):
        await self.fetch_history()
        self.process_history()

        genres = await fetch_genres(self.session)
        title_genres = await fetch_title_genres(
            self.session, self.start, self.end
        )

        for user_ref in self.status_cache:
            self.calculate_stats(user_ref)
            self.calculate_binges(user_ref)
            self.calculate_scores(user_ref)
            self.calculate_top(user_ref)

            self.stats[user_ref]["genres"] = find_top_genres(
                genres, title_genres, self.status_cache[user_ref]
            )

        contributions = await fetch_contributions(
            self.session, self.start, self.end
        )

        for user_ref in contributions:
            if user_ref in self.stats:
                self.stats[user_ref].update(contributions[user_ref])

        return self.stats

    async def fetch_history(self):
        self.history = await self.session.scalars(
            select(History)
            .filter(
                History.created >= self.start,
                History.created < self.end,
                History.history_type.in_(
                    [
                        constants.HISTORY_WATCH,
                        constants.HISTORY_READ_MANGA,
                        constants.HISTORY_READ_NOVEL,
                    ]
                ),
            )
            .order_by(History.created.asc())
        )

    def calculate_top(self, user_ref):
        for content_type in self.state_cache[user_ref]:
            completed_records = {
                k: v
                for k, v in self.state_cache[user_ref][content_type].items()
                if v["complete_time"] is not None
                and v["score"] is not None
                and v["score"] > 0
            }

            sorted_records = dict(
                sorted(
                    completed_records.items(),
                    key=lambda x: (
                        -x[1]["score"],
                        -x[1]["title_score"],
                        -x[1]["title_scored_by"],
                    ),
                )[:TOP_LIMIT]
            )

            for content_ref in sorted_records:
                entry = sorted_records[content_ref]
                self.stats[user_ref]["top"][content_type].append(
                    {"date": entry["complete_time"], "score": entry["score"]}
                    | entry["content"]
                )

    def calculate_scores(self, user_ref):
        for content_type in self.state_cache[user_ref]:
            min_score = None
            max_score = None
            avg_score = None
            total_score = 0
            score_count = 0

            for content_ref in self.state_cache[user_ref][content_type]:
                score = self.state_cache[user_ref][content_type][content_ref][
                    "score"
                ]

                if not score:
                    continue

                if min_score is None:
                    min_score = score

                if max_score is None:
                    max_score = score

                min_score = min(min_score, score)
                max_score = max(max_score, score)
                total_score += score
                score_count += 1

            if min_score and max_score:
                avg_score = round(total_score / score_count, 2)

            self.stats[user_ref]["score"][content_type]["min"] = min_score
            self.stats[user_ref]["score"][content_type]["max"] = max_score
            self.stats[user_ref]["score"][content_type]["avg"] = avg_score

    def calculate_binges(self, user_ref):
        # Finding consecutive activity days aka binges
        self.stats[user_ref]["binges"] = find_consecutive_days(
            self.activity_days[user_ref]
        )

    def calculate_stats(self, user_ref):
        for content_type in self.status_cache[user_ref]:
            for status in TRACKED_STATUSES:
                count = len(self.status_cache[user_ref][content_type][status])
                self.stats[user_ref]["status"][content_type][status] = count

    def process_history(self):
        for record in self.history:
            content_type = {
                constants.HISTORY_WATCH: "anime",
                constants.HISTORY_READ_MANGA: "manga",
                constants.HISTORY_READ_NOVEL: "novel",
            }.get(record.history_type)

            if not content_type:
                continue

            if "after" not in record.data:
                continue

            self.process_record(record, content_type)

    # Function for initializing user data structures
    def init_user(self, user_ref):
        if user_ref in self.state_cache:
            return

        self.state_cache[user_ref] = {
            "anime": {},
            "manga": {},
            "novel": {},
        }

        self.stats[user_ref] = {
            "version": SUMMARY_VERSION,
            "first_record": None,
            "last_record": None,
            "records_total": 0,
            "top": {"anime": [], "manga": [], "novel": []},
            "genres": {"anime": [], "manga": [], "novel": []},
            "binges": [],
            "status": {
                "anime": {status: 0 for status in TRACKED_STATUSES},
                "manga": {status: 0 for status in TRACKED_STATUSES},
                "novel": {status: 0 for status in TRACKED_STATUSES},
            },
            "score": {
                "anime": {"min": None, "max": None, "avg": None},
                "manga": {"min": None, "max": None, "avg": None},
                "novel": {"min": None, "max": None, "avg": None},
            },
            "volumes_total": 0,
            "chapters_total": 0,
            "duration_total": 0,
            "duration_month": {month: 0 for month in MONTHS},
            "completed": {
                "anime": {month: [] for month in MONTHS},
                "manga": {month: [] for month in MONTHS},
                "novel": {month: [] for month in MONTHS},
            },
            "completed_count": {
                "anime": {month: 0 for month in MONTHS},
                "manga": {month: 0 for month in MONTHS},
                "novel": {month: 0 for month in MONTHS},
            },
            "comments_count": 0,
            "comments_percentile": 0,
            "articles_count": 0,
            "articles_percentile": 0,
            "collections_count": 0,
            "collections_percentile": 0,
            "edits_count": 0,
            "edits_percentile": 0,
        }

        self.status_cache[user_ref] = {
            "anime": {status: [] for status in TRACKED_STATUSES},
            "manga": {status: [] for status in TRACKED_STATUSES},
            "novel": {status: [] for status in TRACKED_STATUSES},
        }

        self.activity_days[user_ref] = []

    def init_content(self, user_ref, content_ref, content_type, content):
        user_state_cache = self.state_cache[user_ref][content_type]
        if content_ref in user_state_cache:
            return

        # We copy here because we don't want to overwite default template
        user_state_cache[content_ref] = copy.deepcopy(
            {
                "anime": DEFAULT_WATCH_ENTRY,
                "manga": DEFAULT_READ_ENTRY,
                "novel": DEFAULT_READ_ENTRY,
            }.get(content_type)
        )

        # NOTE: I hate this
        title_original = content_type != "anime"

        user_state_cache[content_ref]["title_score"] = content.score
        user_state_cache[content_ref]["title_scored_by"] = content.scored_by
        user_state_cache[content_ref]["content"] = {
            "title_original"
            if title_original
            else "title_ja": content.title_original
            if title_original
            else content.title_ja,
            "title_en": content.title_en,
            "title_ua": content.title_ua,
            "image": content.image,
            "slug": content.slug,
        }

    def track_activity_day(self, user_ref, created):
        # Building list of days of user activity to build binges later on
        record_day = round_datetime(utc_to_kyiv(created), 24, 60, 60)
        if record_day not in self.activity_days[user_ref]:
            self.activity_days[user_ref].append(record_day)

    def update_record_timestamps(self, user_ref, created):
        # Getting first and last records
        self.stats[user_ref]["last_record"] = created
        if self.stats[user_ref]["first_record"] is None:
            self.stats[user_ref]["first_record"] = created

    def process_content_update(
        self,
        user_ref,
        content_ref,
        content_type,
        content,
        history_entry,
        created,
    ):
        month = get_month(created)

        # Bunch of variables for cleaner code
        tmp_state = self.state_cache[user_ref][content_type][content_ref]

        before = history_entry.get("before", {})
        after = history_entry["after"]

        # NOTE: I hate this
        title_original = content_type != "anime"

        if history_entry.get("new_watch"):
            tmp_state["new_watch"] = True

        if history_entry.get("new_read"):
            tmp_state["new_read"] = True

        if "status" in after:
            # Here we only store single title completion
            # to prevent double storing rewarches
            if (
                tmp_state["status"] != COMPLETED
                and after["status"] == COMPLETED
                and content.id
                not in self.status_cache[user_ref][content_type][COMPLETED]
            ):
                self.stats[user_ref]["completed_count"][content_type][
                    month
                ] += 1

                if (
                    len(self.stats[user_ref]["completed"][content_type][month])
                    < MONTHLY_DISPLAY_LIMIT
                ):
                    self.stats[user_ref]["completed"][content_type][
                        month
                    ].append(
                        {
                            (
                                "title_original"
                                if title_original
                                else "title_ja"
                            ): content.title_original
                            if title_original
                            else content.title_ja,
                            "title_en": content.title_en,
                            "title_ua": content.title_ua,
                            "image": content.image,
                            "slug": content.slug,
                            "date": created,
                        }
                    )

                tmp_state["complete_time"] = created

            tmp_state["status"] = after["status"]

            status = after["status"]
            if status in TRACKED_STATUSES:
                cache = self.status_cache[user_ref][content_type][status]
                if content.id not in cache:
                    cache.append(content.id)

        else:
            tmp_state["status"] = PLANNED

        if "score" in after and after["score"] is not None:
            tmp_state["score"] = after["score"]

        if "rewatches" in after:
            tmp_state["rewatches"] = after["rewatches"]

        if "rereads" in after:
            tmp_state["rereads"] = after["rereads"]

        if "episodes" in after:
            current_eps = after["episodes"]
            before_eps = before.get("episodes") or 0

            # Reseting in case of rewarch
            if current_eps < before_eps:
                before_eps = 0

            # Calculating new episoded in history entry
            new_episodes = current_eps - before_eps
            tmp_state["total_episodes"] += new_episodes

            # If content has duration specidied
            # calculating user watch duration
            if content.duration:
                new_duration = new_episodes * content.duration

                # TODO: Calculate separately and handle deletes
                self.stats[user_ref]["duration_total"] += new_duration

                self.stats[user_ref]["duration_month"][month] += new_duration

        volumes_changed = False
        if "volumes" in after:
            current_vol = after["volumes"]
            before_vol = before.get("volumes") or 0

            # Reseting in case of new volume
            if current_vol < before_vol:
                before_vol = 0

            if current_vol != before_vol:
                volumes_changed = True

            # Calculating new volumes in history entry
            new_volumes = current_vol - before_vol
            tmp_state["total_volumes"] += new_volumes
            self.stats[user_ref]["volumes_total"] += new_volumes

        if "chapters" in after:
            current_ch = after["chapters"]
            before_ch = before.get("chapters") or 0

            # Reseting in case of new volume
            if current_ch < before_ch or volumes_changed:
                before_ch = 0

            # Calculating new chapters in history entry
            new_chapters = current_ch - before_ch
            tmp_state["total_chapters"] += new_chapters
            self.stats[user_ref]["chapters_total"] += new_chapters

        if content_type == "anime":
            tmp_state["watch_count"] = 1 + tmp_state["rewatches"]
        else:
            tmp_state["read_count"] = 1 + tmp_state["rereads"]

    def process_record(self, record, content_type):
        # content_ref = record.content.slug
        # user_ref = record.user.username
        content_ref = str(record.target_id)
        user_ref = str(record.user_id)
        history_entry = record.data
        content = record.content

        self.init_user(user_ref)
        self.init_content(user_ref, content_ref, content_type, content)
        self.track_activity_day(user_ref, record.created)
        self.update_record_timestamps(user_ref, record.created)

        # Counting total
        self.stats[user_ref]["records_total"] += 1

        self.process_content_update(
            user_ref,
            content_ref,
            content_type,
            content,
            history_entry,
            record.created,
        )
