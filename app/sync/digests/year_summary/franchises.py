from .titles import content_models, ids_chunk_size, title_info, title_ref
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, lazyload
from . import constants as summary_constants
from .lists import list_entry
from sqlalchemy import select, or_
from collections import Counter
from app.utils import chunkify
from datetime import datetime
from app import constants


# Franchises of titles completed in period by anyone in batch
def completed_franchises(users):
    return {
        state["title"]["franchise_id"]
        for user in users.values()
        for state in user["titles"].values()
        if state["complete_time"] and state["title"]["franchise_id"]
    }


def release_order(title):
    return (
        title["year"] is None,
        title["year"] or 0,
        title["start_date"] is None,
        title["start_date"] or datetime.min,
        title["slug"],
    )


# Announced parts and parts without year aren't out yet
def is_released(content):
    return (
        content.year is not None
        and content.status != constants.RELEASE_STATUS_ANNOUNCED
    )


# Every part of given franchises in release order
async def fetch_franchise_parts(session: AsyncSession, franchise_ids):
    parts = {}

    for content_type, model in content_models.items():
        for ids_chunk in chunkify(list(franchise_ids), ids_chunk_size):
            query = (
                select(model)
                .filter(
                    model.franchise_id.in_(ids_chunk),
                    model.deleted == False,  # noqa: E712
                )
                .options(lazyload("*"), joinedload(model.image_relation))
            )

            if content_type == "anime":
                query = query.filter(
                    or_(
                        model.media_type.is_(None),
                        model.media_type.not_in(
                            summary_constants.FRANCHISE_SKIP_MEDIA_TYPES
                        ),
                    )
                )

            for content in await session.scalars(query):
                parts.setdefault(content.franchise_id, []).append(
                    title_info(content_type, content)
                    | {"released": is_released(content)}
                )

    for franchise_parts in parts.values():
        franchise_parts.sort(key=release_order)

    return parts


# Named after earliest TV anime in user's list, otherwise after earliest part
# Completed title gives name when none of its franchise parts are in list
def franchise_name(entries, completed_title):
    listed = [
        entry
        for entry in entries
        if entry["state"] != summary_constants.PART_OUTSIDE
    ]

    for entry in listed:
        if (
            entry["title"]["content_type"] == "anime"
            and entry["media_type"] == constants.MEDIA_TYPE_TV
        ):
            return entry["title"]

    return listed[0]["title"] if listed else title_ref(completed_title)


# User's state of every part, score and status come from list
def summarize_parts(franchise_parts, user_list, completed_now):
    entries = []

    for title in franchise_parts:
        title_key = (title["content_type"], str(title["id"]))
        entry = list_entry(user_list, title)
        score = entry["score"] if entry else None
        status = None

        if title_key in completed_now:
            part_state = summary_constants.PART_NEW

        elif entry and entry["status"] == summary_constants.COMPLETED:
            part_state = summary_constants.PART_EARLIER

        elif entry:
            part_state = summary_constants.PART_LISTED
            status = entry["status"]

        else:
            part_state = summary_constants.PART_OUTSIDE

        # Unreleased part counts only once user has completed it
        if not title["released"] and part_state in [
            summary_constants.PART_LISTED,
            summary_constants.PART_OUTSIDE,
        ]:
            continue

        entries.append(
            {
                "title": title_ref(title),
                "year": title["year"],
                "media_type": title["media_type"],
                "state": part_state,
                "score": score,
                "status": status,
            }
        )

    return entries


# Parts from user's list stay, rest are filled in release order
def cap_parts(entries):
    if len(entries) <= summary_constants.FRANCHISE_PARTS_LIMIT:
        return entries

    kept = set(
        [
            index
            for index, entry in enumerate(entries)
            if entry["state"] != summary_constants.PART_OUTSIDE
        ][: summary_constants.FRANCHISE_PARTS_LIMIT]
    )

    for index in range(len(entries)):
        if len(kept) >= summary_constants.FRANCHISE_PARTS_LIMIT:
            break

        kept.add(index)

    return [entry for index, entry in enumerate(entries) if index in kept]


def summarize_franchises(states, user_list, parts):
    completed_now = {
        (state["title"]["content_type"], str(state["title"]["id"])): state
        for state in states
        if state["complete_time"]
    }

    minutes = Counter()

    for state in states:
        if state["title"]["franchise_id"]:
            minutes[state["title"]["franchise_id"]] += state["minutes"]

    # First title completed in each franchise
    first_completed = {}

    for state in sorted(
        completed_now.values(), key=lambda state: state["complete_time"]
    ):
        franchise_id = state["title"]["franchise_id"]

        if franchise_id in parts:
            first_completed.setdefault(franchise_id, state["title"])

    if not first_completed:
        return None

    rows = []

    for franchise_id, completed_title in first_completed.items():
        entries = summarize_parts(parts[franchise_id], user_list, completed_now)

        states_count = Counter(entry["state"] for entry in entries)

        rows.append(
            {
                "name": franchise_name(entries, completed_title),
                "done": states_count[summary_constants.PART_NEW]
                + states_count[summary_constants.PART_EARLIER],
                "new": states_count[summary_constants.PART_NEW],
                "earlier": states_count[summary_constants.PART_EARLIER],
                "minutes": minutes[franchise_id],
                "entries": entries,
            }
        )

    largest = max(rows, key=lambda row: len(row["entries"]))

    # Most parts completed in year first, then most time spent
    ranking = sorted(rows, key=lambda row: (-row["new"], -row["minutes"]))

    return {
        "total": len(rows),
        "new": sum(1 for row in rows if not row["earlier"]),
        "largest": {
            "name": largest["name"],
            "done": largest["done"],
            "parts": len(largest["entries"]),
        },
        "list": [
            {
                "name": row["name"],
                "done": row["done"],
                "total": len(row["entries"]),
                "parts": cap_parts(row["entries"]),
            }
            for row in ranking[: summary_constants.FRANCHISES_LIMIT]
        ],
    }
