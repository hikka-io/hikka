from .progress import estimate_minutes, find_progress
from . import constants as summary_constants
from app.common.utils import utc_to_kyiv
from collections import defaultdict


# Filling in list by hand looks like impossible amount of watching in one day
def find_backfill_records(history, titles):
    day_records = defaultdict(list)
    day_minutes = defaultdict(int)

    for entry in history:
        content_type = summary_constants.CONTENT_TYPES.get(entry.history_type)

        if not content_type or "after" not in entry.data:
            continue

        title = titles[content_type].get(str(entry.target_id))

        if title is None:
            continue

        day = (entry.user_id, utc_to_kyiv(entry.created).date())
        progress = find_progress(entry.data)

        day_minutes[day] += estimate_minutes(content_type, title, progress)
        day_records[day].append(entry.id)

    return {
        record_id
        for day, minutes in day_minutes.items()
        if minutes > summary_constants.BACKFILL_DAY_LIMIT
        for record_id in day_records[day]
    }


# Kyiv days of backfill records by user
def find_backfill_days(history, backfill):
    days = {}

    for entry in history:
        if entry.id in backfill:
            days.setdefault(str(entry.user_id), set()).add(
                utc_to_kyiv(entry.created).date()
            )

    return days
