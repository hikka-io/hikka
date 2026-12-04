from app.sync.sitemap import generate_sitemap, update_sitemap
from types import SimpleNamespace
from unittest.mock import patch
from app import constants
import pytest
import json


async def test_sitemap(test_session, aggregator_anime):
    result = await generate_sitemap(test_session, constants.CONTENT_ANIME)

    assert len(result) == 17
    assert result[0]["slug"] == "fullmetal-alchemist-brotherhood-fc524a"
    assert (
        result[16]["slug"]
        == "pia-carrot-e-youkoso-sayaka-no-koi-monogatari-227414"
    )


async def test_sitemap_failed_query(test_session, aggregator_anime, tmp_path):
    settings = SimpleNamespace(backend=SimpleNamespace(sitemap_path=tmp_path))
    (tmp_path / "sitemap_manga.json").write_text('[{"slug": "old"}]')

    async def broken_sitemap(session, content_type):
        if content_type == constants.CONTENT_MANGA:
            raise ValueError("Broken query")

        return await generate_sitemap(session, content_type)

    with (
        patch("app.sync.sitemap.get_settings", return_value=settings),
        patch("app.sync.sitemap.generate_sitemap", new=broken_sitemap),
    ):
        with pytest.raises(ValueError):
            await update_sitemap()

    # Failed query leaves previous file in place
    anime = json.loads((tmp_path / "sitemap_anime.json").read_text())
    manga = json.loads((tmp_path / "sitemap_manga.json").read_text())

    assert len(anime) == 17
    assert manga == [{"slug": "old"}]
