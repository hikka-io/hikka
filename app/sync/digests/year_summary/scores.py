from .titles import title_ref, community_fields
from sqlalchemy.ext.asyncio import AsyncSession
from . import constants as summary_constants
from .lists import list_score
from datetime import datetime
from sqlalchemy import select
from app.models import Log
from app import constants


# Score changes between two non-zero scores, oldest first
async def fetch_score_changes(
    session: AsyncSession, user_ids, start: datetime, end: datetime
):
    old_score = Log.data["before"]["score"].as_integer()
    new_score = Log.data["after"]["score"].as_integer()

    result = await session.execute(
        select(
            Log.user_id,
            Log.target_id,
            Log.log_type,
            Log.created,
            Log.data["content_type"].as_string().label("content_type"),
            old_score.label("old"),
            new_score.label("new"),
        )
        .filter(
            Log.user_id.in_(user_ids),
            Log.created >= start,
            Log.created < end,
            Log.log_type.in_(summary_constants.SCORE_LOG_TYPES),
            old_score > 0,
            new_score > 0,
            old_score != new_score,
        )
        .order_by(Log.created.asc(), Log.id.asc())
    )

    score_changes = {}

    for entry in result:
        content_type = (
            "anime"
            if entry.log_type == constants.LOG_WATCH_UPDATE
            else entry.content_type
        )

        score_changes.setdefault(str(entry.user_id), []).append(
            {
                "title_key": (content_type, str(entry.target_id)),
                "old": entry.old,
                "new": entry.new,
                "at": entry.created,
            }
        )

    return score_changes


# First old and last new score per title, changes back are left out
def find_changed_scores(user, score_changes):
    changed = {}

    for change in score_changes:
        state = user["titles"].get(change["title_key"])

        if state is None:
            continue

        entry = changed.setdefault(
            change["title_key"],
            {"title": title_ref(state["title"]), "old": change["old"]},
        )

        entry["new"] = change["new"]
        entry["at"] = change["at"]

    return {
        title_key: entry
        for title_key, entry in changed.items()
        if entry["old"] != entry["new"]
    }


# Scored titles completed in year, in completion order
def score_cards(states, user_list):
    completed = sorted(
        [state for state in states if state["complete_time"]],
        key=lambda state: state["complete_time"],
    )

    cards = []

    for state in completed:
        score = list_score(user_list, state)

        if not score:
            continue

        cards.append(
            {
                "title": title_ref(state["title"]),
                "user": score,
                "completed_at": state["complete_time"],
            }
            | community_fields(state["title"])
        )

    return cards


def score_gap(card):
    return card["user"] - card["community"]


def summarize_scores(user, user_list, changed_scores):
    scores = {}

    cards = score_cards(list(user["titles"].values()), user_list)
    compared = [card for card in cards if card["community"]]

    if cards:
        scores["count"] = len(cards)
        scores["points"] = cards

    if compared:
        gaps = [score_gap(card) for card in compared]

        scores["compared"] = len(compared)
        scores["below"] = sum(1 for gap in gaps if gap < 0)
        scores["mean_gap"] = round(sum(gaps) / len(gaps), 2)

        # Equal gaps keep completion order
        strictest = sorted(
            [card for card in compared if score_gap(card) < 0],
            key=score_gap,
        )

        generous = sorted(
            [card for card in compared if score_gap(card) > 0],
            key=lambda card: -score_gap(card),
        )

        if strictest:
            scores["strictest"] = strictest[
                : summary_constants.SCORE_CARDS_LIMIT
            ]

        if generous:
            scores["generous"] = generous[: summary_constants.SCORE_CARDS_LIMIT]

    changed = sorted(
        changed_scores.values(),
        key=lambda entry: (-abs(entry["new"] - entry["old"]), entry["at"]),
    )

    if changed:
        scores["changed"] = changed[: summary_constants.CHANGED_SCORES_LIMIT]
        scores["changed_count"] = len(changed)
        scores["changed_up"] = sum(
            1 for entry in changed if entry["new"] > entry["old"]
        )
        scores["changed_down"] = sum(
            1 for entry in changed if entry["new"] < entry["old"]
        )

    return scores
