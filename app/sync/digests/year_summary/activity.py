from .constants import MIN_BINGE_DAYS, READING_TYPES
from datetime import timedelta, date
from collections import Counter
from .lists import list_score
from .titles import title_ref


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
        if len(run) >= MIN_BINGE_DAYS
    ]


def completion_note(state, user_list):
    return {
        "title": title_ref(state["title"]),
        "score": list_score(user_list, state),
        "completed_at": state["complete_time"],
    }


# First and last completion of year, first manga or novel among them
def find_notes(states, user_list):
    finished = sorted(
        [state for state in states if state["complete_time"]],
        key=lambda state: state["complete_time"],
    )

    if not finished:
        return None

    notes = {
        "first": completion_note(finished[0], user_list),
        "last": completion_note(finished[-1], user_list),
    }

    for state in finished:
        if state["title"]["content_type"] in READING_TYPES:
            notes["first_reading"] = completion_note(state, user_list)
            break

    return notes


# Activity per Kyiv day of year, backfill days are left out
def summarize_activity(states, user_list, year_start):
    activity = {}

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

    notes = find_notes(states, user_list)

    if notes:
        activity["notes"] = notes

    return activity
