from meilisearch_python_sdk.errors import MeilisearchApiError
from app.sync.search.anime import anime_document_ids_delete
from app.sync.search.anime import update_anime_settings
from app.sync.search.anime import anime_documents
from app.sync.search import service
from sqlalchemy import select, func
from app.models import Anime
from httpx import Response


class FakeIndex:
    uid = "anime"

    def __init__(self):
        self.settings_updates = []
        self.settings = None
        self.batches = []
        self.deleted = []

    async def add_documents(self, documents, primary_key=None):
        self.batches.append(documents)

    async def delete_documents(self, ids):
        self.deleted.extend(ids)

    async def get_settings(self):
        if self.settings is None:
            raise MeilisearchApiError(
                "Index not found",
                Response(404, json={"code": "index_not_found"}),
            )

        return self.settings

    async def update_settings(self, settings):
        self.settings_updates.append(settings)

        # Meilisearch keeps these sorted alphabetically
        self.settings = settings.model_copy(
            update={
                "filterable_attributes": sorted(settings.filterable_attributes),
                "sortable_attributes": sorted(settings.sortable_attributes),
            }
        )


async def test_search_anime_sync(test_session, aggregator_anime):
    index = FakeIndex()

    # Stored year and season win over start date like in database search
    anime = await test_session.scalar(
        select(Anime).filter(Anime.slug == "bocchi-the-rock-9e172d")
    )

    anime.season = "winter"
    anime.year = 2100
    test_session.add(anime)
    await test_session.commit()

    await service.index_documents(
        test_session, index, anime_documents, primary_key="id", limit=5
    )

    # Imported anime are sent in batches paged by content id
    assert [len(batch) for batch in index.batches] == [5, 5, 5, 2]

    ids = [document["id"] for batch in index.batches for document in batch]
    assert len(set(ids)) == 17
    assert ids == sorted(ids)

    document = next(
        document
        for batch in index.batches
        for document in batch
        if document["slug"] == "bocchi-the-rock-9e172d"
    )

    assert document["season"] == "winter"
    assert document["year"] == 2100

    flagged = await test_session.scalar(
        select(func.count(Anime.id)).filter(
            Anime.needs_search_update == True  # noqa: E712
        )
    )

    assert flagged == 0

    # Deleted anime is removed from the index
    anime = await test_session.scalar(
        select(Anime).filter(
            Anime.slug == "fullmetal-alchemist-brotherhood-fc524a"
        )
    )

    anime.needs_search_update = True
    anime.deleted = True
    test_session.add(anime)
    await test_session.commit()

    await service.delete_documents(
        test_session, index, anime_document_ids_delete
    )

    await test_session.refresh(anime)

    assert index.deleted == [anime.content_id]
    assert anime.needs_search_update is False


async def test_search_anime_settings():
    index = FakeIndex()

    # Missing index gets its settings
    await update_anime_settings(index)
    assert len(index.settings_updates) == 1

    # Same settings in Meilisearch order aren't sent again
    await update_anime_settings(index)
    assert len(index.settings_updates) == 1

    # Settings changed outside of sync are put back
    index.settings = index.settings.model_copy(
        update={"searchable_attributes": ["title_ua"]}
    )

    await update_anime_settings(index)
    assert len(index.settings_updates) == 2
