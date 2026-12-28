"""Sprint 1114 (pre-launch order 44, 44A): the classification check a combined analysis skips shows no score."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming
from shared.methodology_trial_balance import COMBINED_SHEETS
from tests.helpers.methodology_outputs import pdf_text, squash
from tests.test_methodology_rollout import _post
from tests.test_sprint1112_combined_sheets_out_of_balance import ROWS, XLSX, _book


def _combined() -> dict[str, Any]:
    return audit_trial_balance_multi_sheet(_book(One=ROWS[:3], Two=ROWS[3:]), "tb.xlsx", ["One", "Two"])


def test_a_combined_analysis_has_no_score_and_the_records_reason():
    result = _combined()
    quality = result["classification_quality"]
    assert quality["quality_score"] is None and quality["total_issues"] is None
    assert quality["skipped"] is True and quality["skip_reason"] == COMBINED_SHEETS
    chart = next(t for t in result["methodology"]["tests"] if t["key"] == "chart")
    assert (chart["status"], chart["reason"]) == ("skipped", quality["skip_reason"])


def test_a_single_sheet_still_has_its_score():
    quality = audit_trial_balance_streaming(_book(One=ROWS), "tb.xlsx")["classification_quality"]
    assert isinstance(quality["quality_score"], float) and isinstance(quality["total_issues"], int)
    assert not quality.get("skipped")


def test_a_failed_analysis_has_no_score():
    quality = audit_trial_balance_streaming(b"Account,Debit,Credit\n", "tb.csv")["classification_quality"]
    assert quality["quality_score"] is None and quality["skipped"] is True


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_the_response_and_the_pdf_say_it_did_not_run():
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/audit/trial-balance",
            files={"file": ("tb.xlsx", _book(One=ROWS[:3], Two=ROWS[3:]), XLSX)},
            data={"force_resubmit": "true", "selected_sheets": '["One", "Two"]'},
        )
    assert response.status_code == 200, response.text[:500]
    body = response.json()
    quality = body["classification_quality"]
    assert quality["quality_score"] is None and quality["total_issues"] is None
    assert quality["skip_reason"] == COMBINED_SHEETS

    text = pdf_text((await _post("/export/pdf", json=body)).content)
    assert squash(f"Unrecognized Account Types {COMBINED_SHEETS.rstrip('.')}") in text
    assert "Nodataqualityissueswereidentified" not in text
