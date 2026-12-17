from .franchises import summarize_franchises, release_order
from . import constants as summary_constants
from collections import Counter
from .titles import title_ref


# Genres of titles completed in year with their share of those titles
def summarize_genres(completed, genres, title_genres):
    counter = Counter()

    for state in completed:
        title = state["title"]
        counter.update(title_genres[title["content_type"]].get(title["id"], []))

    ranking = sorted(
        counter.items(),
        key=lambda entry: (-entry[1], genres[entry[0]]["slug"]),
    )

    return [
        genres[genre_id]
        | {"count": count, "share": round(count / len(completed), 3)}
        for genre_id, count in ranking
    ]


def summarize_studios(completed_anime):
    counter = Counter()
    names = {}

    for state in completed_anime:
        for studio in state["title"]["studios"]:
            counter[studio["slug"]] += 1
            names[studio["slug"]] = studio["name"]

    ranking = sorted(counter.items(), key=lambda entry: (-entry[1], entry[0]))

    return [
        {"slug": slug, "name": names[slug], "count": count}
        for slug, count in ranking[: summary_constants.STUDIOS_LIMIT]
    ]


# Earliest released anime completed in year
def find_oldest(completed_anime):
    dated = [state for state in completed_anime if state["title"]["year"]]

    if not dated:
        return None

    state = min(dated, key=lambda state: release_order(state["title"]))
    return title_ref(state["title"])


def summarize_taste(states, user_list, genres, title_genres, parts):
    completed = [state for state in states if state["complete_time"]]

    completed_anime = [
        state
        for state in completed
        if state["title"]["content_type"] == "anime"
    ]

    sources = Counter(
        summary_constants.SOURCE_LABELS.get(
            state["title"]["source"], summary_constants.SOURCE_OTHER
        )
        for state in completed_anime
        if state["title"]["source"]
    )

    taste = {
        "genres": summarize_genres(completed, genres, title_genres),
        "sources": dict(sources.most_common()),
        "years": sorted(
            state["title"]["year"]
            for state in completed_anime
            if state["title"]["year"]
        ),
        "oldest": find_oldest(completed_anime),
        "studios": summarize_studios(completed_anime),
        "franchises": summarize_franchises(states, user_list, parts),
    }

    return {key: value for key, value in taste.items() if value}
