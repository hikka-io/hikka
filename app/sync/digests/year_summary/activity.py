from sqlalchemy.ext.asyncio import AsyncSession
from datetime import timedelta, datetime, date
from . import constants as summary_constants
from .popularity import find_popular
from sqlalchemy import select, func
from collections import Counter
from .lists import list_score
from .titles import title_ref
from app.models import Log


# Runs of consecutive active Kyiv days
def find_runs(states):
    days = sorted({day for state in states for day in state["days"]})

    runs = []

    for day in days:
        if runs and runs[-1][-1] == day - timedelta(days=1):
            runs[-1].append(day)

        else:
            runs.append([day])

    return runs


def find_binges(states):
    return [
        {"start_date": run[0], "end_date": run[-1], "count": len(run)}
        for run in find_runs(states)
        if len(run) >= summary_constants.MIN_BINGE_DAYS
    ]


def completion_note(state, user_list):
    return {
        "title": title_ref(state["title"]),
        "score": list_score(user_list, state),
        "completed_at": state["complete_time"],
    }


# First and last completion of year, first manga or novel among them
def find_notes(states, user_list, list_counts):
    finished = sorted(
        [state for state in states if state["complete_time"]],
        key=lambda state: state["complete_time"],
    )

    if not finished:
        return None

    notes = {
        "first": completion_note(finished[0], user_list),
        "last": completion_note(finished[-1], user_list),
        "popular": find_popular(finished, list_counts),
    }

    for state in finished:
        if state["title"]["content_type"] in summary_constants.READING_TYPES:
            notes["first_reading"] = completion_note(state, user_list)
            break

    return notes


# List actions per Kyiv hour, logs keep exact time unlike history
async def fetch_log_hours(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    hour = func.date_trunc(
        "hour",
        func.timezone("Europe/Kyiv", func.timezone("UTC", Log.created)),
    ).label("hour")

    result = await session.execute(
        select(Log.user_id, hour, func.count(Log.id).label("count"))
        .filter(
            Log.user_id.in_(user_ids),
            Log.created >= start,
            Log.created < end,
            Log.log_type.in_(summary_constants.ACTIVITY_LOG_TYPES),
        )
        .group_by(Log.user_id, hour)
    )

    log_hours = {}

    for entry in result:
        log_hours.setdefault(str(entry.user_id), []).append(
            (entry.hour, entry.count)
        )

    return log_hours


# Weekday and hour grid starting on Monday, backfill days are left out
def summarize_rhythm(log_hours, backfill_days):
    heatmap = [[0] * 24 for _ in range(7)]

    for hour, count in log_hours:
        if hour.date() not in backfill_days:
            heatmap[hour.weekday()][hour.hour] += count

    total = sum(sum(row) for row in heatmap)

    if not total:
        return {}

    night = sum(
        row[hour] for row in heatmap for hour in summary_constants.NIGHT_HOURS
    )

    return {"heatmap": heatmap, "night_share": round(night / total, 3)}


# Activity per Kyiv day of year, backfill days are left out
def summarize_activity(states, user_list, list_counts, year_start, rhythm):
    activity = dict(rhythm)

    counter = Counter()

    for state in states:
        counter.update(state["days"])

    if counter:
        year_end = date(year_start.year + 1, 1, 1)
        days = [0] * (year_end - year_start).days

        for day, count in counter.items():
            index = (day - year_start).days

            if 0 <= index < len(days):
                days[index] += count

        streak = max(find_runs(states), key=len)

        activity["days"] = days
        activity["active_days"] = sum(1 for count in days if count)
        activity["streak"] = {
            "start": streak[0],
            "end": streak[-1],
            "length": len(streak),
        }

    notes = find_notes(states, user_list, list_counts)

    if notes:
        activity["notes"] = notes

    return activity
