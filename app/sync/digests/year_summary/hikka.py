from . import constants as summary_constants
from .titles import title_ref, title_key
from .persona import percent_rank
from collections import Counter
import statistics


def new_totals():
    return {
        "completions": Counter(),
        "sources": Counter(),
        "genres": Counter(),
        "anime": {},
    }


# Reader's completions added to Hikka-wide totals
def count_completions(totals, completed, title_genres):
    for state in completed:
        title = state["title"]

        totals["completions"][title_key(title)] += 1
        totals["genres"].update(
            title_genres[title["content_type"]].get(title["id"], [])
        )

        if title["content_type"] != "anime":
            continue

        totals["anime"][title_key(title)] = title_ref(title)

        if title["source"]:
            totals["sources"][
                summary_constants.SOURCE_LABELS.get(
                    title["source"], summary_constants.SOURCE_OTHER
                )
            ] += 1


def shares(counter, total):
    return {
        key: round(count / total, 3) for key, count in counter.most_common()
    }


# Figures every reader is compared with, titles median among ranked readers
def summarize_hikka(totals, readers, ranked, genres, list_users):
    completions = totals["completions"]
    completions_total = sum(completions.values())

    completed_counts = sorted(
        len(reader["completed"]) for reader in ranked.values()
    )

    top = sorted(
        totals["anime"],
        key=lambda key: (-completions[key], totals["anime"][key]["slug"]),
    )

    return {
        "users": len(readers),
        "list_users": list_users,
        "completed_counts": completed_counts,
        "titles_median": statistics.median_low(completed_counts or [0]),
        "top": [
            (key, totals["anime"][key], completions[key])
            for key in top[: summary_constants.HIKKA_TOP_LIMIT]
        ],
        "genres": {
            genres[genre_id]["slug"]: share
            for genre_id, share in shares(
                totals["genres"], completions_total
            ).items()
        },
        "sources": shares(totals["sources"], sum(totals["sources"].values())),
    }


# Genre shares are of all completions, same as reader's own in taste
def hikka_block(hikka, reader, taste, ranked):
    reader_genres = [genre["slug"] for genre in taste.get("genres", [])]

    block = {
        "users": hikka["users"],
        "list_users": hikka["list_users"],
        "titles_median": hikka["titles_median"],
        "top": [
            {
                "title": ref,
                "completions": count,
                "user_completed": key in reader["completed"],
            }
            for key, ref, count in hikka["top"]
        ],
        "genres": {
            slug: hikka["genres"][slug]
            for slug in reader_genres
            if slug in hikka["genres"]
        },
        "sources": hikka["sources"],
    }

    if ranked:
        block["titles_percentile"] = percent_rank(
            hikka["completed_counts"], len(reader["completed"])
        )

    return block
