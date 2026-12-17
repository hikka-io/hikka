from . import constants as summary_constants
from .titles import title_ref


# High scores first, then unscored favourites, then most watched
def find_top(by_type, favourites):
    top = {}

    for content_type, states in by_type.items():
        completed = [
            state for state in states if state["complete_time"] is not None
        ]

        scored = sorted(
            [
                state
                for state in completed
                if (state["score"] or 0) >= summary_constants.TOP_MIN_SCORE
            ],
            key=lambda state: (
                -state["score"],
                -(state["title"]["score"] or 0),
                -(state["title"]["scored_by"] or 0),
            ),
        )

        # Titles scored below minimum never fill empty places
        unscored = sorted(
            [state for state in completed if not state["score"]],
            key=lambda state: -state["minutes"],
        )

        favourite_ids = favourites.get(content_type, set())

        places = [(summary_constants.TOP_SCORE, state) for state in scored]

        places += [
            (summary_constants.TOP_FAVOURITE, state)
            for state in unscored
            if str(state["title"]["id"]) in favourite_ids
        ]

        places += [
            (summary_constants.TOP_HOURS, state)
            for state in unscored
            if str(state["title"]["id"]) not in favourite_ids
            and state["minutes"] > 0
        ]

        top[content_type] = [
            {
                "date": state["complete_time"],
                "score": state["score"] or None,
                "minutes": state["minutes"],
                "reason": reason,
            }
            | title_ref(state["title"])
            for reason, state in places[: summary_constants.TOP_LIMIT]
        ]

    return top
