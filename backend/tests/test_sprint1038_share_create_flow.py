"""Sprint 1038 (pre-launch order 36A): share an export end to end through the real routes.

The browser flow the Share link control runs: export (a memo and a CSV), read the
X-Paciolus-Export-Token header from that response, send the bytes and the token to
POST /export-sharing/create with the backend's field names, then open the link
(GET, or POST for a passcode) and get back the export byte for byte.

Real Bearer auth (only ``get_db`` is overridden), so the token is issued by the
same middleware path production uses. R2 is the dict-backed fake from Sprint 880.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path

import pytest

from models import UserTier
from tests.test_export_diagnostics_routes import TestExportCsvPopulationProfile
from tests.test_sprint_880_share_lifecycle import (  # noqa: F401  (fixtures)
    _auth,
    _FakeR2,
    _key,
    api,
    fake_r2,
)

pytestmark = [pytest.mark.usefixtures("bypass_csrf"), pytest.mark.anyio]

TOKEN_HEADER = "X-Paciolus-Export-Token"
POP = TestExportCsvPopulationProfile.PAYLOAD
REPO = Path(__file__).resolve().parents[2]


async def _export_then_share(api, user, endpoint: str, fmt: str, **share_opts):
    export = await api.post(endpoint, json=POP, headers=_auth(user))
    assert export.status_code == 200, export.text
    export_token = export.headers.get(TOKEN_HEADER)
    assert export_token, f"{endpoint} carries no export token"
    body = {
        "tool_name": "population_profile",
        "export_format": fmt,
        "export_data_b64": base64.b64encode(export.content).decode(),
        "export_token": export_token,
        **share_opts,
    }
    created = await api.post("/export-sharing/create", json=body, headers=_auth(user))
    return export, created


@pytest.mark.parametrize(
    ("endpoint", "fmt", "how"),
    [
        ("/export/population-profile-memo", "pdf", "get"),
        ("/export/population-profile-memo", "pdf", "post"),
        ("/export/csv/population-profile", "csv", "get"),
        ("/export/csv/population-profile", "csv", "post"),
    ],
)
async def test_exported_file_is_shared_and_downloaded_byte_for_byte(
    api, make_user, fake_r2: _FakeR2, endpoint: str, fmt: str, how: str
):
    user = make_user(email=f"s1038_{fmt}_{how}@example.com", tier=UserTier.PROFESSIONAL)
    export, created = await _export_then_share(api, user, endpoint, fmt)
    assert created.status_code == 200, created.text
    payload = created.json()
    share_token = payload["share_token"]
    assert payload["tool_name"] == "population_profile"
    assert payload["export_format"] == fmt
    assert fake_r2.objects[_key(share_token)] == export.content

    if how == "get":
        download = await api.get(f"/export-sharing/{share_token}")
    else:
        download = await api.post(f"/export-sharing/{share_token}/download", json={})
    assert download.status_code == 200
    assert download.content == export.content


async def test_passcode_share_downloads_through_post_only(api, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1038_passcode@example.com", tier=UserTier.ENTERPRISE)
    export, created = await _export_then_share(
        api, user, "/export/population-profile-memo", "pdf", passcode="Str0ng-Passcode", single_use=True
    )
    assert created.status_code == 200, created.text
    share_token = created.json()["share_token"]
    assert created.json()["has_passcode"] is True and created.json()["single_use"] is True

    assert (await api.get(f"/export-sharing/{share_token}")).status_code == 404
    download = await api.post(f"/export-sharing/{share_token}/download", json={"passcode": "Str0ng-Passcode"})
    assert download.status_code == 200
    assert download.content == export.content
    again = await api.post(f"/export-sharing/{share_token}/download", json={"passcode": "Str0ng-Passcode"})
    assert again.status_code == 404  # single use


async def test_weak_passcode_is_refused_with_the_message_the_dialog_shows(api, make_user, fake_r2: _FakeR2):
    user = make_user(email="s1038_weak@example.com", tier=UserTier.PROFESSIONAL)
    _, created = await _export_then_share(api, user, "/export/csv/population-profile", "csv", passcode="aaaaaaaaaaaa")
    assert created.status_code == 400
    assert created.json()["message"] == "Passcode must include at least 3 of: lowercase, uppercase, digit, symbol."
    assert fake_r2.objects == {}


@pytest.mark.parametrize("tier", [UserTier.FREE, UserTier.SOLO])
async def test_plans_without_sharing_are_refused(api, make_user, fake_r2: _FakeR2, tier):
    user = make_user(email=f"s1038_{tier.value}@example.com", tier=tier)
    body = {
        "tool_name": "population_profile",
        "export_format": "csv",
        "export_data_b64": base64.b64encode(b"a,b\n").decode(),
        "export_token": "x.y",
    }
    r = await api.post("/export-sharing/create", json=body, headers=_auth(user))
    assert r.status_code == 403
    assert fake_r2.objects == {}


def test_share_refusals_the_frontend_lets_through_are_real_backend_messages():
    """Each export-sharing entry in the frontend's safe-message list is a message the backend sends."""
    transport = (REPO / "frontend" / "src" / "utils" / "transport.ts").read_text(encoding="utf-8")
    block = transport.split("// Export sharing (Sprint 1038)", 1)[1].split("\n", 1)[1].split("];", 1)[0]
    messages = re.findall(r"'([^']+)'", block)
    assert messages
    backend = "".join(
        (REPO / "backend" / p).read_text(encoding="utf-8")
        for p in ("routes/export_sharing.py", "shared/passcode_security.py", "shared/entitlement_checks.py")
    )
    backend = backend.replace("{PASSCODE_MIN_LENGTH}", "10").replace("{PASSCODE_MAX_LENGTH}", "128")
    for message in messages:
        assert message in backend, message
