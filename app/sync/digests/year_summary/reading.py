from app.models import MangaAuthor, NovelAuthor, Person
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, lazyload
from .titles import title_ref, ids_chunk_size
from . import constants as summary_constants
from .lists import list_score, list_status
from collections import Counter
from app.utils import chunkify
from sqlalchemy import select


author_models = {
    "manga": (MangaAuthor, "manga_id"),
    "novel": (NovelAuthor, "novel_id"),
}


# Authors of every manga and novel in batch, with their roles
async def fetch_authors(session: AsyncSession, titles):
    authors = {}
    person_ids = set()

    for content_type, (model, content_field) in author_models.items():
        ids = [title["id"] for title in titles[content_type].values()]

        for ids_chunk in chunkify(ids, ids_chunk_size):
            result = await session.scalars(
                select(model).filter(
                    getattr(model, content_field).in_(ids_chunk)
                )
            )

            for author in result.unique():
                content_id = getattr(author, content_field)
                title_key = (content_type, str(content_id))
                roles = [role.slug for role in author.roles]

                authors.setdefault(title_key, []).append(
                    (str(author.person_id), roles)
                )

                person_ids.add(author.person_id)

    persons = {}

    for ids_chunk in chunkify(list(person_ids), ids_chunk_size):
        result = await session.scalars(
            select(Person)
            .filter(Person.id.in_(ids_chunk))
            .options(lazyload("*"), joinedload(Person.image_relation))
        )

        for person in result:
            persons[str(person.id)] = {
                "slug": person.slug,
                "name_ua": person.name_ua,
                "name_en": person.name_en,
                "name_native": person.name_native,
                "image": person.image,
            }

    return authors, persons


# Person with most chapters read, author of both story and art wins ties
def find_author(states, authors, persons):
    chapters = Counter()
    titles = {}
    roles = {}

    for state in states:
        title = state["title"]

        if not state["chapters"]:
            continue

        for person_ref, person_roles in authors.get(
            (title["content_type"], str(title["id"])), []
        ):
            if person_ref not in persons:
                continue

            chapters[person_ref] += state["chapters"]
            roles.setdefault(person_ref, set()).update(person_roles)

            # Title with most chapters read for each person
            if (
                person_ref not in titles
                or state["chapters"] > titles[person_ref]["chapters"]
            ):
                titles[person_ref] = state

    if not chapters:
        return None

    person_ref = min(
        chapters,
        key=lambda ref: (
            -chapters[ref],
            -sum(
                1
                for role in summary_constants.AUTHOR_ROLES
                if role in roles[ref]
            ),
            "story" not in roles[ref],
            persons[ref]["slug"],
        ),
    )

    return {
        "person": persons[person_ref],
        "roles": [
            role
            for role in summary_constants.AUTHOR_ROLES
            if role in roles[person_ref]
        ],
        "chapters": chapters[person_ref],
        "title": title_ref(titles[person_ref]["title"]),
    }


# Anime and manga or novel of same franchise, both touched in year
def find_crossovers(by_type, user_list):
    anime_by_franchise = {}

    for state in by_type["anime"]:
        franchise_id = state["title"]["franchise_id"]

        if franchise_id:
            anime_by_franchise.setdefault(franchise_id, []).append(state)

    crossovers = [
        {
            "anime": title_ref(anime["title"]),
            "source": title_ref(source["title"]),
            "anime_score": list_score(user_list, anime),
            "source_score": list_score(user_list, source),
            "source_chapters": source["chapters"],
            "anime_at": anime["first_time"],
            "source_at": source["first_time"],
        }
        for content_type in summary_constants.READING_TYPES
        for source in by_type[content_type]
        for anime in anime_by_franchise.get(source["title"]["franchise_id"], [])
    ]

    crossovers.sort(
        key=lambda entry: (
            min(entry["anime_at"], entry["source_at"]),
            entry["anime"]["slug"],
            entry["source"]["slug"],
        )
    )

    return crossovers[: summary_constants.CROSSOVERS_LIMIT]


def summarize_reading(by_type, user_list, authors, persons):
    states = [
        state
        for content_type in summary_constants.READING_TYPES
        for state in by_type[content_type]
        if state["chapters"] or state["volumes"] or state["complete_time"]
    ]

    if not states:
        return None

    anime_franchises = {
        entry["franchise_id"]
        for (content_type, _), entry in user_list.items()
        if content_type == "anime" and entry["franchise_id"]
    }

    states.sort(
        key=lambda state: (
            -state["chapters"],
            -state["volumes"],
            state["first_time"],
        )
    )

    counts = Counter(state["title"]["content_type"] for state in states)

    reading = {
        "count": dict(counts),
        "titles": [
            {
                "title": title_ref(state["title"]),
                "chapters": state["chapters"],
                "volumes": state["volumes"],
                "score": list_score(user_list, state),
                "status": list_status(user_list, state),
                "has_anime": state["title"]["franchise_id"] in anime_franchises,
            }
            for state in states[: summary_constants.READING_TITLES_LIMIT]
        ],
    }

    author = find_author(states, authors, persons)
    crossovers = find_crossovers(by_type, user_list)

    if author:
        reading["author"] = author

    if crossovers:
        reading["crossovers"] = crossovers

    return reading
