"""
Sprint 1028: the practice settings page no longer edits or sends weighted
materiality (no analysis applies it yet; owner decision 2026-12-23).

The page's save body now leaves the key out. The route updates the stored
value only when the key is present, so a saved non-default configuration
survives a save from the page unchanged.
"""

from __future__ import annotations

import pytest

from tests.test_sprint994_practice_settings_save import _WEIGHTED, _get, _page_bodies, _put


def _page_body_without_weighted() -> dict:
    body = _page_bodies()[0]
    body.pop("weighted_materiality")
    return body


@pytest.mark.usefixtures("bypass_csrf")
class TestStoredWeightedMaterialityKept:
    @pytest.mark.asyncio
    async def test_a_page_save_without_the_key_leaves_the_stored_config_unchanged(self, override_auth_verified):
        stored = await _put({"weighted_materiality": _WEIGHTED})
        assert stored.status_code == 200, stored.text
        assert stored.json()["weighted_materiality"] == _WEIGHTED

        body = _page_body_without_weighted()
        assert "weighted_materiality" not in body
        saved = await _put(body)
        assert saved.status_code == 200, saved.text
        assert saved.json()["weighted_materiality"] == _WEIGHTED

        reloaded = await _get()
        assert reloaded.status_code == 200, reloaded.text
        assert reloaded.json()["weighted_materiality"] == _WEIGHTED
        # The rest of the page's save still lands.
        assert reloaded.json()["je_testing_config"] == body["je_testing_config"]

    @pytest.mark.asyncio
    async def test_a_new_user_keeps_the_default_after_a_page_save(self, override_auth_verified):
        before = (await _get()).json()["weighted_materiality"]
        saved = await _put(_page_body_without_weighted())
        assert saved.status_code == 200, saved.text
        assert (await _get()).json()["weighted_materiality"] == before
