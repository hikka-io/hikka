from . import constants as summary_constants
from .lists import list_score, list_count
from .titles import title_ref


# Completed title held in most lists
def find_popular(states, list_counts):
    completed = [state for state in states if state["complete_time"]]

    if not completed:
        return None

    state = max(
        completed, key=lambda state: list_count(list_counts, state["title"])
    )

    return {
        "title": title_ref(state["title"]),
        "list_count": list_count(list_counts, state["title"]),
    }


# Completed titles scored high enough, gems once cut-offs are known
def find_gem_candidates(states, user_list, list_counts):
    candidates = []

    for state in states:
        if not state["complete_time"]:
            continue

        score = list_score(user_list, state)

        if score < summary_constants.GEM_MIN_SCORE:
            continue

        candidates.append(
            {
                "title": title_ref(state["title"]),
                "score": score,
                "list_count": list_count(list_counts, state["title"]),
                "completed_at": state["complete_time"],
            }
        )

    return candidates


# Most lists title may have and still be gem, per content type
def find_gem_cutoffs(completions, list_counts):
    counts_by_type = {}

    for content_type, title_id in completions:
        counts_by_type.setdefault(content_type, []).append(
            list_counts.get((content_type, title_id), 0)
        )

    cutoffs = {}

    for content_type, counts in counts_by_type.items():
        counts.sort()
        cutoffs[content_type] = counts[
            int((len(counts) - 1) * summary_constants.GEM_LIST_SHARE)
        ]

    return cutoffs


# Fewest listed titles first
def summarize_gems(candidates, cutoffs):
    gems = sorted(
        [
            candidate
            for candidate in candidates
            if candidate["list_count"]
            <= cutoffs.get(candidate["title"]["content_type"], -1)
        ],
        key=lambda gem: (gem["list_count"], -gem["score"], gem["completed_at"]),
    )

    if not gems:
        return {}

    return {"count": len(gems), "titles": gems[: summary_constants.GEMS_LIMIT]}
