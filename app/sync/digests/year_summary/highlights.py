from .titles import title_ref, community_score, community_fields
from . import constants as summary_constants
from .lists import list_score, list_status


# How far user score is above community, unknown community counts as none
def community_gap(title, score):
    community = community_score(title)
    return score - community if community else 0


# Highest score, most above community among equal scores, then earliest
def score_order(state, score):
    return (
        -score,
        -community_gap(state["title"], score),
        state["complete_time"],
    )


def find_title_of_year(states, user_list):
    completed = [
        (state, list_score(user_list, state))
        for state in states
        if state["complete_time"]
    ]

    candidates = [
        entry
        for entry in completed
        if entry[1] >= summary_constants.TOP_MIN_SCORE
    ]

    if not candidates:
        return None

    state, score = min(candidates, key=lambda entry: score_order(*entry))

    title_of_year = {
        "title": title_ref(state["title"]),
        "score": score,
        "completed_at": state["complete_time"],
        "tens": sum(
            1
            for _, value in completed
            if value == summary_constants.PERFECT_SCORE
        ),
    } | community_fields(state["title"])

    if state["title"].get("opening"):
        title_of_year["opening"] = state["title"]["opening"]

    return title_of_year


# Anime with most watching time in year
def find_most_watched(states, user_list):
    watched = [state for state in states if state["minutes"] > 0]

    if not watched:
        return None

    state = min(
        watched, key=lambda entry: (-entry["minutes"], entry["first_time"])
    )

    # Range is shown only when it matches watched episodes
    episodes_from = state["episodes_from"]
    episodes_to = state["episodes_to"]

    if (
        episodes_from is None
        or episodes_to is None
        or episodes_to - episodes_from + 1 != state["episodes"]
    ):
        episodes_from = episodes_to = None

    return {
        "title": title_ref(state["title"]),
        "minutes": state["minutes"],
        "episodes": state["episodes"],
        "episodes_from": episodes_from,
        "episodes_to": episodes_to,
        "status": list_status(user_list, state),
    }
