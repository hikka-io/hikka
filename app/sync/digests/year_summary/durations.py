from . import constants as summary_constants


def sum_months(states):
    return [
        sum(state["months"][month] for state in states) for month in range(12)
    ]


# Watching and reading time, reading types kept apart
def summarize_time(by_type):
    time = {}

    anime = by_type["anime"]
    episodes = sum(state["episodes"] for state in anime)

    if episodes:
        time["anime_minutes"] = sum(state["minutes"] for state in anime)
        time["anime_by_month"] = sum_months(anime)
        time["episodes"] = episodes

    for content_type in summary_constants.READING_TYPES:
        states = by_type[content_type]
        chapters = sum(state["chapters"] for state in states)
        volumes = sum(state["volumes"] for state in states)

        if not chapters and not volumes:
            continue

        minutes = sum(state["minutes"] for state in states)
        by_month = sum_months(states)

        time.setdefault("reading_minutes", {})[content_type] = minutes
        time.setdefault("reading_by_month", {})[content_type] = by_month
        time.setdefault("chapters", {})[content_type] = chapters
        time.setdefault("volumes", {})[content_type] = volumes

    return time
