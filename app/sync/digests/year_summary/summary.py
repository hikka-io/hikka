from .activity import find_binges, summarize_activity, summarize_rhythm
from .highlights import find_title_of_year, find_most_watched
from .scores import find_changed_scores, summarize_scores
from .contributions import summarize_contrib
from . import constants as summary_constants
from .community import summarize_community
from app.common.utils import utc_to_kyiv
from .reviews import summarize_reviews
from .reading import summarize_reading
from .durations import summarize_time
from .genres import find_top_genres
from .taste import summarize_taste
from .lists import count_planned
from .titles import title_ref
from .top import find_top


def group_by_type(user):
    by_type = {
        content_type: []
        for content_type in summary_constants.CONTENT_TYPES.values()
    }

    for state in user["titles"].values():
        by_type[state["title"]["content_type"]].append(state)

    return by_type


def count_statuses(by_type):
    return {
        content_type: {
            status: sum(1 for state in states if status in state["statuses"])
            for status in summary_constants.TRACKED_STATUSES
        }
        for content_type, states in by_type.items()
    }


def status_ids(by_type):
    return {
        content_type: {
            status: [
                state["title"]["id"]
                for state in states
                if status in state["statuses"]
            ]
            for status in summary_constants.TRACKED_STATUSES
        }
        for content_type, states in by_type.items()
    }


# Min, max and average of scores set during period
def summarize_score_range(by_type):
    scores = {}

    for content_type, states in by_type.items():
        values = [state["score"] for state in states if state["score"]]

        scores[content_type] = {
            "min": min(values) if values else None,
            "max": max(values) if values else None,
            "avg": round(sum(values) / len(values), 2) if values else None,
        }

    return scores


def collect_completed(by_type):
    completed = {}
    completed_count = {}

    for content_type, states in by_type.items():
        completed[content_type] = {
            month: [] for month in summary_constants.MONTHS
        }
        completed_count[content_type] = {
            month: 0 for month in summary_constants.MONTHS
        }

        finished = sorted(
            [state for state in states if state["complete_time"]],
            key=lambda state: state["complete_time"],
        )

        for state in finished:
            month = summary_constants.MONTHS[
                utc_to_kyiv(state["complete_time"]).month - 1
            ]
            completed_count[content_type][month] += 1

            if (
                len(completed[content_type][month])
                < summary_constants.MONTHLY_DISPLAY_LIMIT
            ):
                completed[content_type][month].append(
                    title_ref(state["title"]) | {"date": state["complete_time"]}
                )

    return completed, completed_count


def summarize(user, context):
    genres = context["genres"]
    title_genres = context["title_genres"]
    states = list(user["titles"].values())
    user_list = user["list"]

    by_type = group_by_type(user)
    completed, completed_count = collect_completed(by_type)
    time = summarize_time(by_type)

    anime_by_month = time.get("anime_by_month", [0] * 12)

    stats = {
        "version": summary_constants.SUMMARY_VERSION,
        "first_record": user["first_record"],
        "last_record": user["last_record"],
        "records_total": user["records_total"],
        "top": find_top(by_type, user["favourites"], user_list),
        "genres": find_top_genres(genres, title_genres, status_ids(by_type)),
        "binges": find_binges(states),
        "status": count_statuses(by_type),
        "score": summarize_score_range(by_type),
        "duration_total": time.get("anime_minutes", 0),
        "duration_month": dict(zip(summary_constants.MONTHS, anime_by_month)),
        "chapters_total": sum(
            sum(state["chapters"] for state in by_type[content_type])
            for content_type in summary_constants.READING_TYPES
        ),
        "volumes_total": sum(
            sum(state["volumes"] for state in by_type[content_type])
            for content_type in summary_constants.READING_TYPES
        ),
        "completed": completed,
        "completed_count": completed_count,
        "comments_count": 0,
        "comments_percentile": 0,
        "articles_count": 0,
        "articles_percentile": 0,
        "collections_count": 0,
        "collections_percentile": 0,
        "edits_count": 0,
        "edits_percentile": 0,
    }

    rhythm = summarize_rhythm(user["log_hours"], user["backfill_days"])
    changed_scores = find_changed_scores(user, user["score_changes"])

    blocks = {
        "activity": summarize_activity(
            states,
            user_list,
            context["list_counts"],
            context["year_start"],
            rhythm,
        ),
        "time": time,
        "reading": summarize_reading(
            by_type, user_list, context["authors"], context["persons"]
        ),
        "taste": summarize_taste(
            states, user_list, genres, title_genres, context["parts"]
        ),
        "scores": summarize_scores(user, user_list, changed_scores),
        "title_of_year": find_title_of_year(states, user_list),
        "most_watched": find_most_watched(by_type["anime"], user_list),
        "community": summarize_community(user),
        "contrib": summarize_contrib(user["edits"], context["edit_images"]),
        "reviews": summarize_reviews(user["reviews"], changed_scores),
        "planned": count_planned(user_list),
    }

    # Page leaves out sections without block
    stats.update({key: value for key, value in blocks.items() if value})

    return stats
