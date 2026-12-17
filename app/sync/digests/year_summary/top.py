from . import constants as summary_constants
from .highlights import score_order
from .titles import title_ref
from .lists import list_score


# High scores first, then unscored favourites, then most watched
def find_top(by_type, favourites, user_list):
    top = {}

    for content_type, states in by_type.items():
        completed = [
            (state, list_score(user_list, state))
            for state in states
            if state["complete_time"] is not None
        ]

        # Same order title of year is picked by
        scored = sorted(
            [
                entry
                for entry in completed
                if entry[1] >= summary_constants.TOP_MIN_SCORE
            ],
            key=lambda entry: score_order(*entry),
        )

        # Titles scored below minimum never fill empty places
        unscored = sorted(
            [entry for entry in completed if not entry[1]],
            key=lambda entry: -entry[0]["minutes"],
        )

        favourite_ids = favourites.get(content_type, set())

        places = [(summary_constants.TOP_SCORE, entry) for entry in scored]

        places += [
            (summary_constants.TOP_FAVOURITE, entry)
            for entry in unscored
            if str(entry[0]["title"]["id"]) in favourite_ids
        ]

        places += [
            (summary_constants.TOP_HOURS, entry)
            for entry in unscored
            if str(entry[0]["title"]["id"]) not in favourite_ids
            and entry[0]["minutes"] > 0
        ]

        top[content_type] = [
            {
                "date": state["complete_time"],
                "score": score or None,
                "minutes": state["minutes"],
                "reason": reason,
            }
            | title_ref(state["title"])
            for reason, (state, score) in places[: summary_constants.TOP_LIMIT]
        ]

    return top
