from .progress import find_progress, estimate_minutes
from . import constants as summary_constants
from app.common.utils import utc_to_kyiv
from collections import Counter


def new_user():
    return {
        "titles": {},
        "first_record": None,
        "last_record": None,
        "records_total": 0,
    }


def new_title(title):
    return {
        "title": title,
        "status": None,
        "statuses": set(),
        "score": None,
        "first_time": None,
        "complete_time": None,
        "minutes": 0,
        "months": [0] * 12,
        "days": Counter(),
        "episodes": 0,
        "episodes_from": None,
        "episodes_to": None,
        "chapters": 0,
        "volumes": 0,
    }


# Rebuilds every reader's year title by title from history
def replay_history(history, titles, backfill):
    users = {}

    for entry in history:
        user = users.setdefault(str(entry.user_id), new_user())
        content_ref = str(entry.target_id)

        if entry.history_type in summary_constants.DELETE_TYPES:
            content_type = summary_constants.DELETE_TYPES[entry.history_type]
            user["titles"].pop((content_type, content_ref), None)
            continue

        content_type = summary_constants.CONTENT_TYPES[entry.history_type]
        title = titles[content_type].get(content_ref)

        if title is None or "after" not in entry.data:
            continue

        user["records_total"] += 1
        user["last_record"] = entry.created

        if user["first_record"] is None:
            user["first_record"] = entry.created

        state = user["titles"].setdefault(
            (content_type, content_ref), new_title(title)
        )

        apply_entry(state, entry, entry.id in backfill)

    return users


def apply_entry(state, entry, backfill):
    before = entry.data.get("before", {})
    after = entry.data["after"]
    status = after.get("status")

    if state["first_time"] is None:
        state["first_time"] = entry.created

    # Rows without status keep the one title already had
    if status is not None:
        # Only first completion counts, rewatches don't repeat it
        if (
            status == summary_constants.COMPLETED
            and before.get("status") != summary_constants.COMPLETED
            and state["complete_time"] is None
        ):
            state["complete_time"] = entry.created

        if status in summary_constants.TRACKED_STATUSES:
            state["statuses"].add(status)

        state["status"] = status

    if after.get("score") is not None:
        state["score"] = after["score"]

    # Time stats leave out days when list was filled in by hand
    if backfill:
        return

    local = utc_to_kyiv(entry.created)
    progress = find_progress(entry.data)
    minutes = estimate_minutes(
        state["title"]["content_type"], state["title"], progress
    )

    for field in summary_constants.PROGRESS_FIELDS:
        state[field] += progress[field]

    # Rewatch starts range from first episode
    if progress["episodes"]:
        if state["episodes_from"] is None:
            state["episodes_from"] = (
                after["episodes"] - progress["episodes"] + 1
            )

        state["episodes_to"] = after["episodes"]

    state["minutes"] += minutes
    state["months"][local.month - 1] += minutes
    state["days"][local.date()] += 1
